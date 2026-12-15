# Deploying Blood Bank (free)

| Part | Service | Free plan notes |
| --- | --- | --- |
| Database | **Neon** (PostgreSQL) | Stays online; plenty of space for this app |
| Backend API (Django) | **Render** | Sleeps after 15 min with no visitors; the first visit then takes up to a minute (the site shows a "waking up" message) |
| Frontend (React) | **Vercel** | Fast, always on |
| Email (optional) | **Brevo** | 300 emails a day. Used for password resets and request approved/declined emails. New users **don't** need to confirm their email |

Do the steps in this order. It takes about 30–45 minutes the first time.

> **Before you start:** the code must be on GitHub, because Render and Vercel deploy from there. The repo can be private.

---

## 1. Database: Neon

1. Sign in at https://console.neon.tech and click **New project**.
2. Name it `blood-bank`. For **Region**, choose **AWS Asia Pacific (Singapore)**, the same region the backend will run in.
3. Once it's created, click **Connect**. Make sure **Connection pooling is turned off**, then copy the connection string. It looks like:
   ```
   postgresql://neondb_owner:xxxx@ep-xxxx.ap-southeast-1.aws.neon.tech/neondb?sslmode=require
   ```
   Keep it somewhere private; it's a password. You'll paste it into Render as `DATABASE_URL`.

## 2. Email: Brevo (optional)

Email **confirmation is turned off** on the hosted site (`REQUIRE_EMAIL_VERIFICATION=False` in `render.yaml`), so people can register and log in straight away. Brevo is only needed for:
- **Forgot password** emails
- emails telling requesters their request was approved or declined

**Skipping Brevo?** Leave the four email values blank in step 3. Everything else works; the "Forgot password?" link hides itself and no emails are sent. You can add Brevo later.

1. Create a free account at https://www.brevo.com.
2. Add a **sender**: go to *Senders, Domains & Dedicated IPs → Senders → Add a sender*. Use an email address you own (your Gmail is fine) and click the confirmation link Brevo emails you.
3. Get your SMTP details: *SMTP & API → SMTP* tab. Note the **Login** (looks like `xxxxxx@smtp-brevo.com`) and click **Generate a new SMTP key**. Copy the key now; Brevo only shows it once.

You now have:
- `EMAIL_HOST_USER` = the SMTP **Login**
- `EMAIL_HOST_PASSWORD` = the SMTP **key**
- `DEFAULT_FROM_EMAIL` = `Blood Bank <the-sender-you-verified@gmail.com>`

> Emails sent "from" a Gmail address through Brevo can land in spam. That's fine for a portfolio. If you later buy a domain, verify it in Brevo and send from it.

## 3. Backend: Render

1. Sign in at https://render.com with your GitHub account.
2. Click **New → Blueprint**, pick your `Blood-Bank` repo and branch, and click **Apply**. Render reads `render.yaml` and creates the `blood-bank-api` service.
3. It asks for the secret values:

   | Key | Value |
   | --- | --- |
   | `DATABASE_URL` | Neon connection string (step 1) |
   | `EMAIL_HOST_USER` | Brevo SMTP login (or leave blank) |
   | `EMAIL_HOST_PASSWORD` | Brevo SMTP key (or leave blank) |
   | `DEFAULT_FROM_EMAIL` | `Blood Bank <your-verified-sender@gmail.com>` (or leave blank) |
   | `FRONTEND_URL` | `https://example.com` for now (you'll fix it in step 5) |
   | `CORS_ALLOWED_ORIGINS` | `https://example.com` for now |

4. Wait for the first deploy (5–10 minutes). The build installs everything, sets up the database tables in Neon and creates the demo accounts.
5. Open `https://<your-service>.onrender.com/api/health/`. You should see `{"status": "ok"}`. Copy that base address (e.g. `https://blood-bank-api.onrender.com`).

## 4. Frontend: Vercel

1. Sign in at https://vercel.com with GitHub and click **Add New → Project**. Import the `Blood-Bank` repo.
2. Leave the settings as they are (`vercel.json` already sets them). Under **Environment Variables**, add:
   - `VITE_API_URL` = `https://<your-service>.onrender.com/api`
3. Click **Deploy**. When it finishes, copy your site address, e.g. `https://blood-bank-rajan.vercel.app`.

## 5. Connect the two

Back in Render → `blood-bank-api` → **Environment**, change:
- `FRONTEND_URL` = your Vercel address (no slash at the end)
- `CORS_ALLOWED_ORIGINS` = the same address

Save. Render redeploys automatically (a few minutes).

## 6. Check it works

Open your Vercel site and try:
- [ ] Home page shows blood stock and the demo news post
- [ ] **Log in → Try as staff** opens the staff dashboard
- [ ] **Register** a new account → you're logged straight in (no email confirmation)
- [ ] If you set up Brevo: **Forgot password** sends a reset email, and approving a request emails the requester

## 7. Your own admin account (optional)

The free Render plan has no command line, so create it from your Mac against the Neon database:

```bash
cd backend
source .venv/bin/activate
DATABASE_URL='<your Neon connection string>' python manage.py createsuperuser
```

Then log in at `https://<your-service>.onrender.com/admin/` or on the site itself.

---

## Updating the site later

Push to the branch Render and Vercel are watching. Both redeploy on their own, and database changes are applied during Render's build.

## Resetting the demo data

If visitors mess up the demo, run this from your Mac (it only touches demo records):

```bash
DATABASE_URL='<your Neon connection string>' python manage.py seed_demo --reset
```

## Things to know

- **Uploads are off** on the hosted site. Render's free plan deletes uploaded files on every deploy, and a public demo shouldn't collect medical documents. The upload field hides itself.
- **The demo banner** ("This is a demo project…") shows whenever `DEMO_MODE` is `True`. Set it to `False` in Render to run it as a real service. The demo buttons disappear too.
- **Never commit** `backend/.env` or paste the Neon string, Brevo key or secret key into code. They belong only in Render's Environment settings.
- If something fails, check Render → `blood-bank-api` → **Logs** first.
