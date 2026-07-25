# Attendance Tracking System

A web-based attendance tracking system for corporate training, built for
**Expert Choice CIS** (Belgorod, Russia) during a development practice in June–July 2026.

The company tracked attendance by hand: teachers recorded who showed up in notebooks or Excel
files and sent them to an administrator over Telegram or email, who then spent **3–5 hours**
consolidating data from 5–10 teachers. Formats varied, records went missing, and mistakes turned
into disputes at grading time. This system replaces that process with a single REST API and web
interface.

---

## Screenshots

**Auto-generated API documentation (Swagger UI)**

![Swagger API documentation](docs/screenshots/swagger-api.png)

**Admin dashboard**

![Admin dashboard](docs/screenshots/admin-dashboard.png)

**Schedule conflict detection** — the API rejects overlapping bookings with `409 Conflict`

![Schedule conflict detection](docs/screenshots/schedule-conflicts.png)

*(All data shown is fictional test data.)*

---

## Features

**Authentication & access control**
- Login returning a signed JWT token; passwords stored only as bcrypt hashes
- Three roles — `admin`, `teacher`, `curator` — checked by middleware on every protected request
- Default administrator account created automatically on first launch

**Administrative panel (REST API)**
- **Teachers** — full CRUD, linked to user accounts; deletion blocked while lessons are scheduled
- **Courses** — full CRUD with pagination (20 per page) and cascade delete of related groups,
  schedules and lessons
- **Groups** — full CRUD, filtering by course, unique names within a course
- **Students** — full CRUD, bulk import from CSV, search by name
- **Schedule** — full CRUD with filters by course, group, teacher and date range

**Business logic**
- **Conflict detection** — a teacher or a group can never be double-booked; two entries conflict
  when they fall on the same date and their time intervals overlap
- **Automatic lesson creation** — every schedule entry generates its linked lesson; edits sync the
  date, deletes cascade
- **Validation** — Pydantic schemas enforce date (`YYYY-MM-DD`) and time (`HH:MM`) formats,
  non-empty fields, uniqueness, and rules such as "end date cannot precede start date"

**Integration**
- Interactive API documentation at `/docs` (Swagger / OpenAPI)
- CORS enabled and static files served, so the API and web interface run from one command

---

## Tech stack

| Layer | Technology |
|---|---|
| Language | Python 3.14 |
| Web framework | FastAPI 0.138 (Uvicorn) |
| Database | SQLite via SQLAlchemy 2.0 (ORM) |
| Validation | Pydantic 2.13 |
| Auth | JWT (python-jose) + bcrypt |
| Files | python-multipart (CSV import), openpyxl |
| Frontend | HTML / CSS / JavaScript |

---

## Quick start

```bash
git clone https://github.com/Shakarneh/attendance-tracking-system.git
cd attendance-tracking-system
pip install -r requirements.txt
uvicorn main:app --reload
```

| URL | What |
|---|---|
| http://127.0.0.1:8000 | Web interface |
| http://127.0.0.1:8000/docs | Interactive API documentation |

The database and an administrator account are created automatically on first launch —
default credentials are in `config.py` (change them before any real deployment).

> **Note:** `config.py` ships with a placeholder `SECRET_KEY` and default admin credentials for
> local development. Both must be replaced with environment-based values in production.

---

## Project structure

```
attendance-tracking-system/
├── main.py              # FastAPI entry point — routers, CORS, static files, startup
├── config.py            # settings: JWT, database path, default admin
├── database.py          # SQLAlchemy engine, session factory, get_db()
├── models/              # ORM tables: User, Teacher, Course, Group, Student, Schedule, Lesson
├── schemas/             # Pydantic request/response schemas
├── routers/             # endpoints: auth, users, teachers, courses, groups, students, schedule
├── middleware/auth.py   # JWT verification + role checks (require_admin, require_teacher)
├── utils/               # security (hashing, JWT), bootstrap (default admin), validators
├── static/              # web interface
└── docs/                # API reference + screenshots
```

One file per model, schema and router group — each layer is isolated so the team could work in
parallel without stepping on each other.

---

## API reference

Full endpoint documentation with parameters and example responses:
**[`docs/api_endpoints.md`](docs/api_endpoints.md)**

Authentication uses form data, not JSON:

```bash
curl -X POST http://127.0.0.1:8000/api/login \
     -d "username=admin&password=admin123"
```

Send the returned token on every protected request:

```
Authorization: Bearer <access_token>
```

| Group | Endpoints |
|---|---|
| Auth | `POST /api/login` · `GET /api/me` |
| Users | `POST /api/users` |
| Teachers | `GET POST /api/teachers` · `GET PUT DELETE /api/teachers/{id}` |
| Courses | `GET POST /api/courses` · `GET PUT DELETE /api/courses/{id}` |
| Groups | `GET POST /api/groups` · `GET PUT DELETE /api/groups/{id}` |
| Students | `GET POST /api/students` · `POST /api/students/import` · `GET PUT DELETE /api/students/{id}` |
| Schedule | `GET POST /api/schedule` · `GET PUT DELETE /api/schedule/{id}` |

HTTP status codes follow the layer that rejected the request:
`401` invalid/missing token · `403` wrong role · `404` not found ·
`409` business rule (duplicate, schedule conflict) · `422` validation error.

---

## Team

Built by a student team during a practice at Expert Choice CIS:

| Member | Responsibility |
|---|---|
| **Mohammed Shakarneh** | Backend — authentication, role-based access control, the full administrative API, schedule conflict detection, validation |
| **Ekaterina Bogdan** | Analysis and project management, database schema and ERD, web interface |
| **Roman Nikolaenko** | Attendance marking, reports and CSV/Excel export |

---

## Roadmap

- [ ] Attendance marking endpoints and teacher interface
- [ ] Attendance summary and final grading reports
- [ ] CSV / Excel report export
- [ ] Move configuration to environment variables
- [ ] Automated test suite
