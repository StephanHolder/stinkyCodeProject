# COMP 3613 Student Accommodation (Phase 2 starter)

Flawed baseline **0.2.0** built on [uwidcit/faststart](https://github.com/uwidcit/faststart) (`96ccfce`).

FastStart provides the SSR shell, JWT cookie auth, SQLModel, `manage.py`, and Render/Docker wiring. The student-accommodation scenario adds domain models/services and a JSON API under `/api` (see `/docs`).

## Quick start

```text
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # Windows: Copy-Item .env.example .env
python manage.py init
python manage.py run
```

Open http://127.0.0.1:5000 — SSR auth shell; scenario JSON under `/api` and OpenAPI at `/docs`.

Use **Create an account** to register as a landlord or student. Students choose either a student-ID account or a provisional account. Student-ID accounts sign in with their ID number; provisional students and landlords use their username. A provisional student can add an ID later from the signed-in home page. The current app records the submitted ID but does not verify it against a university registry.

## Seeded API accounts

| Username | Website login | API login (email) | Password | Role |
| --- | --- | --- | --- | --- |
| `admin` | `admin` | `admin@example.com` | `admin-dev` | admin |
| `student` | `202012345` (student ID) | `student@example.com` | `stud-dev` | student (registered ID) |
| `incoming` | `incoming` | `incoming@example.com` | `stud-dev` | student (provisional incoming) |
| `landlord` | `landlord` | `landlord@example.com` | `land-dev` | landlord |
| `landlord2` | `landlord2` | `landlord2@example.com` | `land-dev` | landlord |

Use the website login identifier and password in the Website login column. For JSON login, use `POST /api/auth/login` with `{"email","password"}` from the API login and Password columns. Other scenario endpoints identify the caller with the `X-User-Id` header (demo auth).

## Student brief

See [`ASSIGNMENT.md`](ASSIGNMENT.md) and [`docs/ACCEPTANCE.md`](docs/ACCEPTANCE.md).

## Tests

```bash
python -m pytest tests -q
```

## Listing lifecycle (State pattern)

A listing is always in exactly one status. Each status is a class in `app/states/` that allows only its own transitions. Anything else is refused with `409`. `ListingService` checks roles and ownership, then calls the state.

| Status | Allowed actions → new status |
| --- | --- |
| pending | approve → approved; provisionally_accept → provisional; reject → rejected; withdraw → withdrawn |
| provisional | approve → approved; reject → rejected; resubmit → pending; withdraw → withdrawn |
| approved | activate → active; force_deactivate → admin_deactivated; withdraw → withdrawn |
| rejected | resubmit → pending |
| active | deactivate → inactive; force_deactivate → admin_deactivated; withdraw → withdrawn |
| inactive | activate → active; withdraw → withdrawn |
| admin_deactivated | none (terminal; landlord cannot reactivate) |
| withdrawn | none (terminal) |

Admins perform approve, provisionally_accept, reject and force_deactivate. Rejection requires a non-empty `rejection_reason`, which the owning landlord can read. Force-deactivation also requires a non-empty `deactivation_reason`. The owning landlord performs activate, deactivate, resubmit and withdraw. Only `active` listings are visible to students. Admins can review pending and provisional listings in the oldest-first, paginated `/api/admin/listings/queue`. Landlords can read their own listings and reasons through `/api/landlord/listings`.

The `/admin` page includes forms to approve, provisionally accept, or reject queued listings, and to force-deactivate approved or active listings.

Example (PowerShell): admin approves the seeded pending listing, then its landlord activates it.
```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:5000/api/listings/2/transition -Headers @{"X-User-Id"="1"} -ContentType "application/json" -Body '{"action":"approve"}'
Invoke-RestMethod -Method Post http://127.0.0.1:5000/api/listings/2/transition -Headers @{"X-User-Id"="4"} -ContentType "application/json" -Body '{"action":"activate"}'
```

## Structure

`app/states/` (State pattern) · `app/services/` (rules and roles) · `app/repositories/` (database access) · `app/routers/` (HTTP) · `tests/`.

## Deploy

`render.yaml` is a Render Blueprint (web service plus Postgres). On start it runs `python manage.py init --no-drop` (creates tables and seeds) and then the app. Health check: `/health`.
