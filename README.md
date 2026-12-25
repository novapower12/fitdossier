# 🏋️ FitDossier — Live Occupancy & Smart Gym Management System

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Render-10b981?style=for-the-badge)](https://api.fitdossier.me)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)

**FitDossier** is a full-stack gym attendance, live occupancy tracking, and membership management web application built with **FastAPI**, **SQLAlchemy**, and **Neon PostgreSQL**. It helps members check live crowd levels before heading in, and gives gym owners a dark-zinc & emerald console to track expiring memberships with one-click WhatsApp reminders.

🔗 **Live App:** https://api.fitdossier.me  
📊 **Admin Console:** https://api.fitdossier.me/admin  
📘 **Interactive API Docs (Swagger):** https://api.fitdossier.me/docs

---

## ✨ Key Features

- 📡 **Live Crowd Occupancy Meter:** Tracks active check-ins in real time (*Low Crowd*, etc.) and auto-expires forgotten check-outs after 90 minutes.
- 🔐 **Google OAuth 2.0 & Role Access:** Persistent session login via **Authlib** and **Starlette `SessionMiddleware`**, with database-backed `admin` role checks (`members.role = 'admin'`) for `/admin`.
- 📱 **WhatsApp Attendance Streaks & Alerts:** Members can link their WhatsApp number via `POST /api/me/phone` for streak tracking and updates.
- 📊 **Owner Analytics Dashboard:** Dark-zinc & emerald UI with KPI cards, a **Chart.js** Peak Hours bar chart, revenue tracking, and plan renewals.
- 👥 **Member Directory Controls:** Search and filter members, add new members (with `+1 Mo`, `+3 Mo`, `+1 Yr` shortcuts), save inline email updates, and delete records.
- 💬 **1-Click WhatsApp Expiry Reminders:** Flags members expiring within 3 days or already expired with pre-filled WhatsApp renewal links.
- 🌱 **Auto-Seeded Demo Data:** Seeds sample members, payments, and attendance records on first boot for quick testing.

---

## 🛠️ Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python, FastAPI, Uvicorn, Pydantic |
| **Authentication** | Google OAuth 2.0 (Authlib), Starlette `SessionMiddleware` |
| **Database & ORM** | Neon PostgreSQL (Production / Render), SQLite (Local Dev), SQLAlchemy |
| **Frontend** | HTML5, JavaScript (Fetch API), Tailwind CSS, Chart.js |
| **Deployment** | Render (Auto-deploy connected to GitHub) |

---

## 🔌 Core API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/auth/login` | Initiates Google OAuth 2.0 sign-in flow |
| `GET` | `/auth/callback` | Handles OAuth callback, creates/updates member record, starts session |
| `GET` | `/auth/logout` | Clears the current user session |
| `GET` | `/api/me` | Returns logged-in member profile and role from session |
| `POST` | `/api/me/phone` | Saves or updates member's WhatsApp number |
| `GET` | `/api/members` | Returns members for the admin directory |
| `POST` | `/api/members` | Registers a new gym member with fee & expiry date |
| `GET` | `/api/members/expiring?days=3` | Lists expired and soon-to-expire members with WhatsApp URLs |
| `POST` | `/api/members/{id}/renew` | Extends a member's plan and logs payment *(verify admin route prefix in `main.py`)* |
| `GET` | `/api/stats` | Returns total members, revenue, expiring count, and peak-hour data |

---

## 📂 Project Structure

```text
fitdossier/
├── main.py              # FastAPI app, OAuth routes, REST API endpoints & demo seeding
├── database.py          # SQLAlchemy engine & session setup (PostgreSQL / SQLite)
├── models.py            # ORM models (Member, Attendance, Payment)
├── schemas.py           # Pydantic request/response schemas
├── requirements.txt     # Python dependencies for Render deployment
└── static/
    ├── index.html       # Member check-in page & live occupancy UI
    └── admin.html       # Dark-zinc & emerald owner dashboard with Chart.js