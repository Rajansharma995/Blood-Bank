# Blood Bank

A web app for running a small blood bank. The public can check blood stock, registered users can sign up as donors and request blood for a patient, and staff can review requests, manage stock and record donations.

**Stack:** Django 5 + Django REST Framework + SimpleJWT (API) · React 18 + React Router + Vite (frontend) · SQLite

## Features

| Who | What they can do |
| --- | --- |
| Anyone | See live stock per blood group, read news/donation-camp posts |
| Registered user | Register as a donor, request blood (with optional doctor's note upload), track request status, cancel pending requests, change/reset password |
| Staff | Dashboard with pending and emergency counts; approve or decline requests (approving takes units out of stock, and the requester is emailed); **find compatible donors** for a request; record donations (adds to stock, with a 90-day minimum gap between donations); adjust stock with a required reason; **full stock history** (who changed what, when and why); search and filter donors and requests |

## Quick start

You need Python 3.10+ and Node 18+.

### 1. Backend (API on http://127.0.0.1:8000)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # then set DJANGO_SECRET_KEY (see the comment in the file)
python manage.py migrate           # creates the database and the 8 blood-group stock rows
python manage.py createsuperuser   # this account is staff
python manage.py runserver
```

If you don't set the email settings, emails are printed in this terminal instead of being sent, and **new users are logged straight in** (email confirmation only switches on once real email sending is configured; see `REQUIRE_EMAIL_VERIFICATION` in `.env.example`).

**Demo data (great for showing the project):**

```bash
python manage.py seed_demo          # demo accounts + sample donors, requests, stock and a news post
python manage.py seed_demo --reset  # put the demo data back to its starting state
```

Then set `DEMO_MODE=True` in `backend/.env` and restart the server. The login page shows **Try as a user** and **Try as staff** buttons, so visitors can look around without signing up. Demo accounts can't change their password. Never use demo mode with real patient data.

### 2. Frontend (http://localhost:3000)

```bash
npm install
cp .env.example .env.local         # only needed if the API isn't at http://127.0.0.1:8000/api
npm run dev
```

Log in with the superuser to see the **Staff** pages. To make another account staff, open http://127.0.0.1:8000/admin/ and tick **Is admin** on that user.

## Tests

```bash
cd backend && python manage.py test account   # 42 API tests: auth, email confirmation, permissions, stock maths, validation
npm test                                      # frontend smoke tests (Vitest)
```

## API overview

All endpoints are under `/api/`. Send `Authorization: Bearer <access token>` for anything that needs a login. Errors always look like `{"detail": "...", "errors": {"field": ["..."]}}`.

| Method & path | Access | Purpose |
| --- | --- | --- |
| `GET auth/config/` | public | `email_verification` on/off, donation interval, and demo accounts when `DEMO_MODE` is on |
| `POST auth/register/` | public (rate-limited) | Creates the account. With email confirmation on, emails a link (no login yet); otherwise returns `user` + tokens |
| `POST auth/verify-email/<token>/` | public | Confirms the email and returns `user` + tokens |
| `POST auth/resend-verification/` | public (rate-limited) | `{"email": ...}`: sends a fresh link (same reply for everyone) |
| `POST auth/login/` | public (rate-limited) | Returns `user` + `token.access` / `token.refresh`. Unconfirmed accounts get 403 with `"code": "email_not_verified"` |
| `POST auth/refresh/` | public | New access token from a refresh token |
| `POST auth/logout/` | user | Blacklists the refresh token |
| `GET auth/profile/` | user | Current user |
| `POST auth/change-password/` | user | Needs the current password |
| `POST auth/password-reset/` | public (rate-limited) | Emails a reset link (same reply whether or not the email exists) |
| `POST auth/password-reset/<uid>/<token>/` | public | Set the new password |
| `GET stock/` | public | Units per blood group |
| `POST stock/<id>/adjust/` | staff | `{"change": 3, "note": "why"}` or `{"change": -2, ...}`; stock can never go below 0 |
| `GET stock-history/` | staff | Every stock change with who, when and why (`?stock__blood_group=`, `?reason=manual\|donation\|request`) |
| `GET/POST donors/` | user | Users see their own entries, staff see all (`?search=`, `?blood_group=`, `?eligible=true\|false`). Each donor includes `is_eligible` and `next_eligible_date` |
| `POST donors/<id>/record-donation/` | staff | Adds to stock and updates donation count/date. Too soon after the last donation → 400 with `"code": "donor_not_eligible"`; send `{"override": true, "note": "why"}` to record anyway |
| `GET/POST requests/` | user | Users see their own, staff see all (`?status=`, `?emergency=true`, `?search=`) |
| `GET requests/<id>/matching-donors/` | staff | Compatible donors for the patient: exact group first, eligible donors before resting ones |
| `POST requests/<id>/approve/`, `decline/` | staff | Optional `{"note": "..."}`; approve checks and deducts stock atomically |
| `GET posts/` | public | News; staff can create, edit and delete |

## Deploying

The hosted setup has **email confirmation turned off** (`REQUIRE_EMAIL_VERIFICATION=False`): new users log in straight after registering. Email (Brevo) is optional and only used for password resets and request updates.


**Step-by-step guide for Render + Vercel + Neon + Brevo (all free): see [DEPLOY.md](DEPLOY.md).**

In general: set `DJANGO_DEBUG=False`, a strong `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS` and `FRONTEND_URL`. HTTPS redirects, secure cookies and HSTS turn on automatically when debug is off. Serve `backend/media/` (uploads) from your web server or a storage bucket, and build the frontend with `npm run build` (output in `dist/`).

## What changed in v2 (2026 rework of the 2022 version)

**Security and privacy**
- Removed the hard-coded Django secret key, Gmail password and Firebase keys; all settings now come from `.env`.
- Removed the committed `db.sqlite3` (25 real user accounts) and patient photos from the repo.
- Donor and recipient personal details are now visible only to staff and to the person who submitted them. Before, any logged-in user could list everyone.
- Password strength rules are now applied on register, change and reset. Changing your password needs the current one. Password reset no longer reveals whether an email is registered.
- Rate limits on login, register and password reset. Shorter-lived access tokens (30 min) with refresh-token rotation, and logout actually works now (the blacklist app was missing).
- Uploads are restricted to JPG/PNG/PDF and capped at 5 MB.

**Reliability**
- Fixed data loss: loading the donor list used to **delete every donor older than 7 days**.
- Approving a request used to delete it. Requests now keep a status (`pending` / `approved` / `declined`) with who reviewed them and when. Approval also used to happen on a GET request.
- Blood stock is now real (it used to be a count of donor sign-ups). Approvals and donations update it inside database transactions, so stock can't go negative or be double-counted.
- Missing records return 404 instead of crashing with a 500. A broken password-reset link no longer crashes the server.
- Email failures are logged and no longer break the request that triggered them.
- Fixed validation: phone numbers are stored as text, emails up to 254 characters (donor emails were capped at 20), the invalid "P Null" blood group is gone, and dates in the past are rejected.
- 24 backend tests and 3 frontend tests, plus an end-to-end browser run of the full user and staff flow.

**Frontend**
- Moved from Create React App (deprecated) to Vite.
- One API client with automatic token refresh and readable error messages. Protected routes for user and staff pages.
- Pages that were only placeholders now work: stock management, request handling, donor management, the password-reset page and the account page. The fake employee registration form is gone; staff are created in the Django admin.
- Removed unused dependencies (`firebase`, `axios`, `bootstrap`, `node`, `fetch-api`, `react-jwt`, `react-table`).
- Responsive layout with a mobile menu, per-field form errors, loading states and a 404 page.

## v2.1: four new features

- **Email confirmation.** When real email sending is configured, new users get a link by email and can't log in until they open it. The link logs them straight in and works for 3 days. The login page offers to resend it. Accounts that existed before this update, and anyone made with `createsuperuser`, count as confirmed.
- **Minimum gap between donations.** Donors show "Can donate" or "Rests until <date>" (90 days by default; set `MIN_DONATION_INTERVAL_DAYS` in `.env`). Recording a donation too soon is blocked; staff can override only by giving a reason, which is saved in the stock history. The donors page can filter by who can donate now.
- **Find donors for a request.** On the requests page, **Find donors** lists everyone whose blood group is compatible with the patient's: exact matches first, then other compatible groups (for example, O- for an A- patient), with donors who can't donate yet at the bottom. Phone numbers are tap-to-call.
- **Stock history.** Every stock change (manual adjustment, donation or approved request) is saved with the amount, the new total, who did it, when, and why. Manual changes need a reason. The history is read-only, even in the Django admin, and can be filtered by blood group and reason.

After updating, run `python manage.py migrate` once to add the new tables.

> Database note: v2 starts with fresh migrations. Delete any old `db.sqlite3` and run `python manage.py migrate`.
