# GymPulse — Live Occupancy & Smart Gym Management System

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Render-10b981?style=for-the-badge)](https://gym-pulse-6rli.onrender.com)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)

**GymPulse** is a full-stack gym attendance, live occupancy tracking, and membership management web application built with **FastAPI**, **SQLAlchemy**, and **PostgreSQL**. It solves two real-world gym problems: helping members check live crowd levels before heading in, and helping gym owners track expiring memberships with one-click WhatsApp reminders.

🔗 **Live App:** https://gym-pulse-6rli.onrender.com  
📊 **Admin Dashboard:** https://gym-pulse-6rli.onrender.com/admin  
📘 **Interactive API Docs (Swagger):** https://gym-pulse-6rli.onrender.com/docs

---

## ✨ Key Features

- **Live Crowd Occupancy Meter:** Tracks active check-ins in real time and categorizes gym traffic (*Low Crowd*, etc.), automatically expiring forgotten check-outs after 90 minutes.
- **Google OAuth 2.0 Authentication:** Persistent session-based login via **Authlib** and **Starlette SessionMiddleware** for seamless member check-ins.
- **WhatsApp Attendance Streaks & Alerts:** Members can link their WhatsApp number via `POST /api/me/phone` to unlock streak tracking and holiday updates.
- **Owner Analytics Dashboard:** Interactive peak-hour visit charts (**Chart.js**), total revenue tracking, member directory, and instant plan renewals (`+1 Month`).
- **1-Click WhatsApp Expiry Reminders:** Automatically flags members whose memberships are expiring within 3 days or already expired, with pre-filled WhatsApp renewal links.
- **Auto-Seeded Demo Data:** Initializes sample members, payments, and attendance records on first boot so recruiters can explore live analytics immediately.

---

## 🛠️ Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python, FastAPI, Uvicorn, Pydantic |
| **Authentication** | Google OAuth 2.0 (Authlib), Starlette `SessionMiddleware` |
| **Database & ORM** | PostgreSQL (Production / Render), SQLite (Local Dev), SQLAlchemy |
| **Frontend** | HTML5, JavaScript (Fetch API), Tailwind CSS, Chart.js |
| **Deployment** | Render (Auto-deploy connected to GitHub) |

---

## 🔌 Core API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/auth/login` | Initiates Google OAuth 2.0 sign-in flow |
| `GET` | `/auth/callback` | Handles OAuth callback, creates/updates member record, starts session |
| `GET` | `/auth/logout` | Clears the current user session |
| `GET` | `/api/me` | Returns logged-in member profile from session |
| `POST` | `/api/me/phone` | Saves or updates member's WhatsApp number in PostgreSQL |
| `GET` | `/api/members` | Returns all members for the admin directory |
| `POST` | `/api/members` | Registers a new gym member with fee & expiry date |
| `GET` | `/api/members/expiring?days=3` | Lists expired and soon-to-expire members with WhatsApp URLs |
| `POST` | `/api/members/{id}/renew` | Extends a member's plan and logs payment |
| `GET` | `/api/stats` | Returns total members, revenue, expiring count, and peak-hour data |

---

## 📂 Project Structure

```text
gym-pulse/
├── main.py              # FastAPI app, OAuth routes, REST API endpoints & demo seeding
├── database.py          # SQLAlchemy engine & session setup (PostgreSQL / SQLite)
├── models.py            # ORM models (Member, Attendance, Payment)
├── schemas.py           # Pydantic request/response schemas
├── requirements.txt     # Python dependencies for Render deployment
└── static/
    ├── index.html       # Member check-in page & live occupancy UI
    └── admin.html       # Owner dashboard with Chart.js & expiry tracker
```

---

## 🚀 Run Locally

1. **Clone the repository**
   ```bash
   git clone [https://github.com/novapower12/gym-pulse.git](https://github.com/novapower12/gym-pulse.git)
   cd gym-pulse
   ```

2. **Create and activate a virtual environment**
   ```bash
   python3 -m venv venv
   source venv/bin/activate   # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set environment variables**
   Create a `.env` file or export the following:
   ```env
   DATABASE_URL=sqlite:///./gym.db
   SECRET_KEY=your-secret-key
   GOOGLE_CLIENT_ID=your-google-client-id
   GOOGLE_CLIENT_SECRET=your-google-client-secret
   ```

5. **Start the server**
   ```bash
   uvicorn main:app --reload
   ```
   Open http://127.0.0.1:8000 in your browser.

---

## 👨‍💻 Author

**Shashikant Bharti**  
GitHub: [@novapower12](https://github.com/novapower12)
