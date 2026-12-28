from datetime import datetime, date, timedelta, timezone
import os
import re
from urllib.parse import quote

from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, RedirectResponse
from authlib.integrations.starlette_client import OAuth
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware
from models import Attendance, Member
import models, schemas
from database import SessionLocal, engine, get_db
from sqlalchemy import func, text

AUTO_EXPIRY_MINUTES = 90

# Create tables on startup
models.Base.metadata.create_all(bind=engine)

# PostgreSQL-only incremental migrations (skip on SQLite)
if engine.dialect.name == "postgresql":
    with engine.connect() as conn:
        conn.execute(text("ALTER TABLE members ADD COLUMN IF NOT EXISTS google_id VARCHAR UNIQUE;"))
        conn.execute(text("ALTER TABLE members ADD COLUMN IF NOT EXISTS email VARCHAR;"))
        conn.execute(text("ALTER TABLE members ADD COLUMN IF NOT EXISTS role VARCHAR DEFAULT 'member';"))
        conn.execute(text("ALTER TABLE members ALTER COLUMN phone DROP NOT NULL;"))
        conn.execute(text("ALTER TABLE members ALTER COLUMN expiry_date DROP NOT NULL;"))
        conn.commit()

ENABLE_DOCS = os.getenv("ENABLE_DOCS", "true").lower() == "true"
app = FastAPI(
    title="FitDossier API",
    version="1.0.0",
    docs_url="/docs" if ENABLE_DOCS else None,
    redoc_url="/redoc" if ENABLE_DOCS else None,
)

SESSION_SECRET = os.environ["SESSION_SECRET"]
app.add_middleware(SessionMiddleware, secret_key=SESSION_SECRET)


def require_admin(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not logged in")

    user = db.query(models.Member).filter(models.Member.id == user_id).first()
    if not user or user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


def _expire_stale_sessions(db: Session, member_id: int | None = None, now: datetime | None = None) -> int:
    """Close abandoned open check-ins older than AUTO_EXPIRY_MINUTES without touching newer visits."""
    ref_time = now or datetime.utcnow()
    cutoff = ref_time - timedelta(minutes=AUTO_EXPIRY_MINUTES)
    query = db.query(models.Attendance).filter(
        models.Attendance.check_out_time.is_(None),
        models.Attendance.check_in_time < cutoff,
    )
    if member_id is not None:
        query = query.filter(models.Attendance.member_id == member_id)

    stale_rows = query.all()
    for row in stale_rows:
        row.check_out_time = row.check_in_time + timedelta(minutes=AUTO_EXPIRY_MINUTES)
    if stale_rows:
        db.commit()
    return len(stale_rows)


# Google OAuth setup
oauth = OAuth()
oauth.register(
    name="google",
    client_id=os.getenv("GOOGLE_CLIENT_ID"),
    client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile"},
)


@app.get("/auth/login")
async def login(request: Request):
    redirect_uri = str(request.url_for("auth_callback"))
    if "fitdossier.me" in redirect_uri:
        redirect_uri = redirect_uri.replace("http://", "https://", 1)
    return await oauth.google.authorize_redirect(request, redirect_uri)


@app.get("/auth/google")
async def google_login_alias():
    return RedirectResponse(url="/auth/login", status_code=307)


@app.get("/auth/callback")
async def auth_callback(request: Request, db: Session = Depends(get_db)):
    token = await oauth.google.authorize_access_token(request)
    user_info = token.get("userinfo")
    if not user_info:
        return RedirectResponse(url="/?error=auth_failed")

    google_id = user_info.get("sub")
    email = (user_info.get("email") or "").strip().lower() or None
    name = user_info.get("name", "FitDossier Member")

    member = db.query(models.Member).filter(models.Member.google_id == google_id).first()
    if not member and email:
        member = db.query(models.Member).filter(func.lower(models.Member.email) == email).first()
        if member:
            member.google_id = google_id

    if not member:
        member = models.Member(
            name=name,
            google_id=google_id,
            email=email,
            role="member",
            is_active=True,
        )
        db.add(member)
    else:
        if email and not member.email:
            member.email = email
        member.is_active = True

    db.commit()
    db.refresh(member)

    request.session["user_id"] = member.id
    request.session["user_email"] = member.email
    request.session["user_name"] = member.name
    return RedirectResponse(url="/")


@app.get("/auth/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/")


@app.get("/api/me")
def get_me(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    if not user_id:
        return {"logged_in": False}

    member = db.query(models.Member).filter(models.Member.id == user_id).first()
    if not member:
        request.session.clear()
        return {"logged_in": False}

    ist_tz = timezone(timedelta(hours=5, minutes=30))
    today = datetime.now(ist_tz).date()

    all_rows = (
        db.query(models.Attendance.check_in_time)
        .filter(models.Attendance.member_id == member.id)
        .all()
    )
    workout_dates = {
        (
            row.check_in_time.replace(tzinfo=timezone.utc).astimezone(ist_tz).date()
            if row.check_in_time.tzinfo is None
            else row.check_in_time.astimezone(ist_tz).date()
        )
        for row in all_rows
        if row.check_in_time
    }

    def prev_weekday(d: date) -> date:
        prev_d = d - timedelta(days=1)
        while prev_d.weekday() >= 5:  # 5 = Saturday, 6 = Sunday
            prev_d -= timedelta(days=1)
        return prev_d

    anchor = today if today.weekday() < 5 else prev_weekday(today + timedelta(days=1))
    if anchor in workout_dates:
        check_date = anchor
    else:
        prior = prev_weekday(anchor)
        check_date = prior if prior in workout_dates else None

    current_streak = 0
    while check_date and check_date in workout_dates and current_streak < 365:
        current_streak += 1
        check_date = prev_weekday(check_date)

    return {
        "logged_in": True,
        "id": member.id,
        "name": member.name or request.session.get("user_name"),
        "email": member.email or request.session.get("user_email"),
        "phone": member.phone,
        "role": member.role or "member",
        "expiry_date": str(member.expiry_date) if member.expiry_date else None,
        "current_streak": current_streak,
    }


@app.get("/api/me/attendance")
def get_my_attendance(
    request: Request,
    days: int = Query(14, ge=7, le=60),
    db: Session = Depends(get_db),
):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not authenticated")

    member = db.query(models.Member).filter(models.Member.id == user_id).first()
    if not member:
        request.session.clear()
        raise HTTPException(status_code=401, detail="Not authenticated")

    today = datetime.utcnow().date()
    start_date = today - timedelta(days=days - 1)
    start_dt = datetime.combine(start_date, datetime.min.time())

    rows = (
        db.query(models.Attendance)
        .filter(
            models.Attendance.member_id == member.id,
            models.Attendance.check_in_time >= start_dt,
        )
        .order_by(models.Attendance.check_in_time.asc())
        .all()
    )

    by_day = {}
    for row in rows:
        day_key = row.check_in_time.date().isoformat()
        entry = by_day.setdefault(
            day_key,
            {"checkins": 0, "first_check_in": None, "last_check_out": None},
        )
        entry["checkins"] += 1
        in_iso = row.check_in_time.isoformat()
        if entry["first_check_in"] is None or in_iso < entry["first_check_in"]:
            entry["first_check_in"] = in_iso
        if row.check_out_time:
            out_iso = row.check_out_time.isoformat()
            if entry["last_check_out"] is None or out_iso > entry["last_check_out"]:
                entry["last_check_out"] = out_iso

    series = []
    present_days = 0
    for offset in range(days):
        d = start_date + timedelta(days=offset)
        key = d.isoformat()
        info = by_day.get(key)
        present = info is not None
        if present:
            present_days += 1
        series.append({
            "date": key,
            "present": present,
            "checkins": info["checkins"] if info else 0,
            "first_check_in": info["first_check_in"] if info else None,
            "last_check_out": info["last_check_out"] if info else None,
        })

    return {
        "days": days,
        "present_days": present_days,
        "absent_days": days - present_days,
        "series": series,
    }


@app.post("/api/me/phone")
async def save_phone(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not logged in")

    data = await request.json()
    phone = (data.get("phone") or "").strip()
    if not phone:
        raise HTTPException(status_code=400, detail="Phone number is required")

    member = db.query(models.Member).filter(models.Member.id == user_id).first()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    existing = db.query(models.Member).filter(
        models.Member.phone == phone,
        models.Member.id != member.id,
    ).first()
    if existing:
        raise HTTPException(
            status_code=400,
            detail="This phone number is already registered to another member.",
        )

    member.phone = phone
    db.commit()
    return {"success": True, "phone": phone}


@app.post("/api/admin/members/{member_id}/email")
async def update_member_email(
    member_id: int,
    request: Request,
    db: Session = Depends(get_db),
    admin: models.Member = Depends(require_admin),
):
    data = await request.json()
    new_email = (data.get("email") or "").strip().lower()
    if new_email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", new_email):
        raise HTTPException(status_code=400, detail="Invalid email format")

    member = db.query(models.Member).filter(models.Member.id == member_id).first()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    if new_email:
        existing = db.query(models.Member).filter(
            func.lower(models.Member.email) == new_email,
            models.Member.id != member.id,
        ).first()
        if existing:
            raise HTTPException(status_code=400, detail="This email is already linked to another member")

    member.email = new_email or None
    db.commit()
    return {"message": f"Email updated for {member.name}", "email": member.email}


app.mount("/static", StaticFiles(directory="static"), name="static")


def seed_demo_data():
    db = SessionLocal()
    try:
        if db.query(models.Member).count() == 0:
            today = date.today()
            demo_members = [
                ("Aarav Sharma", "9876543210", "3 Months", today + timedelta(days=45)),
                ("Priya Verma", "9876543211", "1 Month", today + timedelta(days=2)),
                ("Rohan Singh", "9876543212", "1 Month", today - timedelta(days=3)),
                ("Sneha Patel", "9876543213", "6 Months", today + timedelta(days=120)),
                ("Vikram Rao", "9876543214", "1 Month", today + timedelta(days=1)),
                ("Karan Mehta", "9876543215", "3 Months", today + timedelta(days=18)),
                ("Neha Gupta", "9876543216", "1 Month", today - timedelta(days=1)),
            ]
            created = []
            for name, phone, plan, exp in demo_members:
                m = models.Member(name=name, phone=phone, plan_name=plan, expiry_date=exp, role="member")
                db.add(m)
                db.flush()
                db.add(models.Payment(member_id=m.id, amount=1500 if "3" in plan else 1000, months_added=1))
                created.append(m)

            now = datetime.utcnow()
            for idx in [0, 1, 3, 5]:
                db.add(models.Attendance(member_id=created[idx].id, check_in_time=now - timedelta(minutes=25 + idx * 5)))

            sample_hours = [6, 6, 7, 7, 7, 8, 9, 17, 18, 18, 18, 18, 19, 19, 19, 20, 20, 21]
            for h in sample_hours:
                dt = datetime.utcnow().replace(hour=h, minute=15, second=0, microsecond=0) - timedelta(days=1)
                db.add(models.Attendance(member_id=created[0].id, check_in_time=dt, check_out_time=dt + timedelta(hours=1)))
            db.commit()
    finally:
        db.close()


seed_demo_data()


@app.get("/")
def serve_member_page():
    return FileResponse("static/index.html")


@app.get("/admin")
def serve_admin_page(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    if not user_id:
        return RedirectResponse(url="/")
    user = db.query(models.Member).filter(models.Member.id == user_id).first()
    if not user or user.role != "admin":
        return RedirectResponse(url="/")
    return FileResponse("static/admin.html")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/members")
def list_all_members(
    db: Session = Depends(get_db),
    admin: models.Member = Depends(require_admin),
):
    members = db.query(models.Member).filter(models.Member.role == "member").order_by(models.Member.name.asc()).all()
    today = date.today()
    payments = (
        db.query(models.Payment.member_id, func.coalesce(func.sum(models.Payment.amount), 0))
        .group_by(models.Payment.member_id)
        .all()
    )
    paid_map = {member_id: total for member_id, total in payments}
    return [
        {
            "id": m.id,
            "name": m.name,
            "phone": m.phone or "-",
            "email": m.email,
            "plan_name": m.plan_name,
            "expiry_date": str(m.expiry_date) if m.expiry_date else "-",
            "days_left": (m.expiry_date - today).days if m.expiry_date else None,
            "amount_paid": paid_map.get(m.id, 0),
        }
        for m in members
    ]


@app.delete("/api/members/{member_id}")
def delete_member(
    member_id: int,
    db: Session = Depends(get_db),
    admin: models.Member = Depends(require_admin),
):
    db.query(models.Attendance).filter(models.Attendance.member_id == member_id).delete()
    db.query(models.Payment).filter(models.Payment.member_id == member_id).delete()
    member = db.query(models.Member).filter(models.Member.id == member_id).first()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    db.delete(member)
    db.commit()
    return {"success": True, "message": "Member deleted"}


@app.post("/api/members")
def create_member(
    member: schemas.MemberCreate,
    db: Session = Depends(get_db),
    admin: models.Member = Depends(require_admin),
):
    if member.phone and db.query(models.Member).filter(models.Member.phone == member.phone).first():
        raise HTTPException(status_code=400, detail="Phone number already registered")
    new_member = models.Member(
        name=member.name,
        email=member.email.strip().lower() if member.email else None,
        phone=member.phone,
        plan_name=member.plan_name,
        expiry_date=member.expiry_date,
        role="member",
    )
    db.add(new_member)
    db.commit()
    db.refresh(new_member)
    if member.amount_paid > 0:
        db.add(models.Payment(member_id=new_member.id, amount=member.amount_paid, months_added=1))
        db.commit()
    return {"message": "Member added", "id": new_member.id}


def _resolve_member(request: Request, phone: str | None, db: Session):
    if phone:
        member = db.query(models.Member).filter(models.Member.phone == phone.strip()).first()
        if member:
            return member
    user_id = request.session.get("user_id")
    if user_id:
        return db.query(models.Member).filter(models.Member.id == user_id).first()
    return None


@app.post("/api/checkin")
def check_in(payload: schemas.CheckInRequest, request: Request, db: Session = Depends(get_db)):
    member = _resolve_member(request, payload.phone, db)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found. Register on /admin or try demo: 9876543210")

    now = datetime.utcnow()
    _expire_stale_sessions(db, member_id=member.id, now=now)

    already_inside = db.query(models.Attendance).filter(
        models.Attendance.member_id == member.id,
        models.Attendance.check_out_time.is_(None),
    ).first()
    if already_inside:
        return {"name": member.name, "status": "ok", "message": f"Already checked in, {member.name}!"}

    db.add(models.Attendance(member_id=member.id, check_in_time=now))
    db.commit()

    if not member.expiry_date:
        return {"name": member.name, "status": "active", "note": f"Welcome, {member.name}! Plan details pending at reception."}

    days_left = (member.expiry_date - date.today()).days
    if days_left < 0:
        return {"name": member.name, "status": "expired", "note": f"Plan expired {abs(days_left)} day(s) ago. Please renew at reception."}
    if days_left <= 3:
        return {"name": member.name, "status": "expiring_soon", "note": f"Welcome, {member.name}! Only {days_left} day(s) left on your plan."}
    return {"name": member.name, "status": "active", "note": f"Welcome, {member.name}! {days_left} days left."}


@app.post("/api/checkout")
def check_out(payload: schemas.CheckInRequest, request: Request, db: Session = Depends(get_db)):
    member = _resolve_member(request, payload.phone, db)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    now = datetime.utcnow()
    _expire_stale_sessions(db, member_id=member.id, now=now)

    open_session = db.query(models.Attendance).filter(
        models.Attendance.member_id == member.id,
        models.Attendance.check_out_time.is_(None),
    ).order_by(models.Attendance.check_in_time.desc()).first()
    if not open_session:
        raise HTTPException(status_code=400, detail="No active check-in found")
    open_session.check_out_time = now
    db.commit()
    return {"message": f"Checked out. Great workout, {member.name}!"}


@app.get("/api/crowd/live")
def live_crowd(db: Session = Depends(get_db)):
    now = datetime.utcnow()
    _expire_stale_sessions(db, now=now)
    cutoff = now - timedelta(minutes=AUTO_EXPIRY_MINUTES)
    count = db.query(models.Attendance).filter(
        models.Attendance.check_out_time.is_(None),
        models.Attendance.check_in_time >= cutoff,
    ).count()
    level = "Low" if count < 6 else ("Moderate" if count < 15 else "Busy")
    return {"count": count, "level": level}


@app.get("/api/members/expiring")
def expiring_members(
    days: int = 3,
    db: Session = Depends(get_db),
    admin: models.Member = Depends(require_admin),
):
    limit_date = date.today() + timedelta(days=days)
    members = db.query(models.Member).filter(
        models.Member.expiry_date.isnot(None),
        models.Member.expiry_date <= limit_date,
    ).order_by(models.Member.expiry_date).all()
    results = []
    for m in members:
        days_left = (m.expiry_date - date.today()).days
        msg = f"Hi {m.name}, your gym membership expires on {m.expiry_date}. Please renew at reception to continue!"
        results.append({
            "id": m.id,
            "name": m.name,
            "phone": m.phone,
            "plan_name": m.plan_name,
            "expiry_date": str(m.expiry_date),
            "days_left": days_left,
            "whatsapp_url": f"https://wa.me/91{m.phone}?text={quote(msg)}" if m.phone else None,
        })
    return results


@app.post("/api/members/{member_id}/renew")
def renew_member(
    member_id: int,
    req: schemas.RenewRequest,
    db: Session = Depends(get_db),
    admin: models.Member = Depends(require_admin),
):
    member = db.query(models.Member).filter(models.Member.id == member_id).first()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    base_date = max(member.expiry_date, date.today()) if member.expiry_date else date.today()
    member.expiry_date = base_date + timedelta(days=30 * req.months)
    db.add(models.Payment(member_id=member.id, amount=req.amount, months_added=req.months))
    db.commit()
    return {"message": "Renewed", "new_expiry_date": str(member.expiry_date)}


@app.get("/api/stats")
def stats(
    db: Session = Depends(get_db),
    admin: models.Member = Depends(require_admin),
):
    total_members = db.query(models.Member).count()
    today = date.today()
    expiring = db.query(models.Member).filter(
        models.Member.expiry_date.isnot(None),
        models.Member.expiry_date <= today + timedelta(days=3),
    ).count()
    revenue = db.query(func.coalesce(func.sum(models.Payment.amount), 0)).scalar()
    rows = db.query(models.Attendance.check_in_time).all()
    hour_counts = {}
    for (ts,) in rows:
        if ts:
            hour_counts[ts.hour] = hour_counts.get(ts.hour, 0) + 1
    peak_hours = [{"hour": h, "visits": hour_counts.get(h, 0)} for h in range(6, 22)]
    return {
        "total_members": total_members,
        "expiring_count": expiring,
        "revenue": revenue,
        "peak_hours": peak_hours,
    }