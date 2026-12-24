# J-AGRIC AI

Jigawa Agriculture Citizen AI Agent: farmers register, report agricultural problems (with photos), track them with a public tracking number, apply for government programmes and ask an AI assistant. Extension officers, LGA administrators and state administrators manage complaints from role-specific dashboards.

- **Frontend:** React + TypeScript + Vite (static site)
- **Backend:** FastAPI + SQLAlchemy + Alembic
- **Database:** PostgreSQL (Jigawa's 27 LGAs and 287 wards are seeded by the migrations)
- **AI:** Anthropic Claude behind a provider switch; clearly labelled demo answers until a key is set

## Roles

| Role | Can do |
| --- | --- |
| Farmer | Register, report problems with photos, track and follow up, apply for programmes, use the AI assistant |
| Extension officer | See assigned complaints, record field reports, mark progress |
| LGA administrator | See and manage every complaint in their LGA, assign officers, create officers for their LGA |
| State administrator | State-wide dashboard, reports and CSV export, programmes, create LGA admins and officers |
| Super administrator | Everything above, plus creating state administrators |

Staff cannot register themselves. The first super administrator is created from environment variables (see step 3 below); everyone else is created from **Staff** inside the app.

---

## Go live (about 30 minutes, all in the browser)

You need free accounts on **GitHub**, **Neon** (database), **Render** (API) and **Netlify** (website).

### 1. Put the project on GitHub
Create a new **private** repository and upload the contents of this folder (the `backend` and `frontend` folders and the files next to them). Do not upload any `.env` file.

### 2. Create the database (Neon)
1. Create a project at neon.tech. Choose a region close to Nigeria (Europe/Frankfurt is usually the fastest).
2. Copy the **connection string** (it starts with `postgresql://`). Keep it secret.

Render's own free database expires after 30 days, so use Neon or Supabase for data you want to keep.

### 3. Deploy everything on one address (Render)
The root `Dockerfile` builds the website and the API into **one service**. The website, the API and the database connection all live at a single address, so there is nothing to connect between hosts: no Netlify, no Vercel, no CORS, no API address to type in.

1. In Render choose **New → Blueprint** and select your repository. It reads `render.yaml`.
2. Fill in the variables it asks for:
   - `DATABASE_URL`: the Neon connection string.
   - `BOOTSTRAP_ADMIN_PHONE` and `BOOTSTRAP_ADMIN_PASSWORD`: the first super administrator's phone number and a strong password (at least 10 characters).
3. Deploy (the first build takes a few minutes). On every start the service applies database migrations and creates the super administrator if none exists.
4. Open `https://<your-service>.onrender.com`. That is your live website. `https://<your-service>.onrender.com/health` should show `{"status":"ok"}`.
5. Sign in once (step 5), then **delete `BOOTSTRAP_ADMIN_PASSWORD`** from Render's environment settings.

The service refuses to start in production if `SECRET_KEY` is weak or the database is SQLite. If the deploy fails, read the log: the message says which setting to fix. Page addresses such as `/login` and `/state` work when typed in or refreshed; the API is under `/api`.

### 4. Optional: host the website separately (Netlify, Vercel or one HTML file)
Only needed if you want the website on a different host from the API. Then deploy the API alone (use `backend/Dockerfile`, or keep `render.yaml` but change `dockerfilePath` to `./backend/Dockerfile` and `dockerContext` to `./backend`) and set `ALLOWED_ORIGINS` to the website's address.

**Netlify:** Add new site → Import from Git. Settings are read from `netlify.toml`.
**Vercel:** Add New → Project → import the repository. Settings are read from `vercel.json`.
Add the environment variable `VITE_API_URL` = the API address (no trailing slash), then **redeploy** (it is read at build time).

**Not working? Open `https://<your-website>/status`.** It shows the address the website is using, checks the API, the database and the location data, and tells you what to fix.

| What you see | Fix |
| --- | --- |
| Red bar "not connected to its server" | `VITE_API_URL` is missing (separate hosting only). Add it and redeploy, or type the address on `/status`. |
| "Cannot reach the server" | The API is asleep (wait a minute and refresh), the address is wrong, or `ALLOWED_ORIGINS` on the API does not exactly match the website address. |
| Render deploy fails | Read the log: the first line says which setting to fix. |

**The whole website as one HTML file:** `npm run build:single` (in `frontend/`) creates `frontend/dist-single/index.html` with everything inlined. Upload it as `index.html` to any static host. Open `index.html#/status`, type the API address and tap **Save and re-check**.

### 5. First sign-in and set-up
1. Open your website → **Staff sign in** and use the super administrator phone and password.
2. Go to **Staff** and create state administrators, LGA administrators and extension officers. Each person signs in with their own phone number and should change the password under their account.
3. Under **Local governments** (state dashboard) you can switch LGAs on or off.
4. Under **Manage programmes**, publish the real programmes. No programme data is pre-loaded, so nothing in the app is invented.

### 6. Turn on the real AI assistant (optional)
Create an API key in the Anthropic Console, then on Render set `ANTHROPIC_API_KEY` and `AI_PROVIDER=anthropic`. The key lives only on the server. Until you do this the assistant shows a "Demo mode" banner and gives simple built-in answers. `AI_DAILY_MESSAGE_LIMIT` (default 50 per user per day) controls cost.

### Things to know
- **Render's free plan sleeps** after about 15 minutes without traffic, so the first request can take up to a minute. Upgrade the API to a paid instance (Starter) for an always-on service before launching publicly.
- **Backups:** turn on backups/point-in-time restore for the database in Neon. Complaint photos are stored in the database, so they are included.
- **Custom domain:** add it in Render under Settings → Custom Domains.
- **Rate limiting** is held in the API's memory. It is correct for one API instance. If you scale to several instances, move it to a shared store such as Redis.
- Use the audit log table (`audit_logs`) to review who signed in, changed statuses, exported data or created accounts.

---

## Run on your computer

You need Python 3.12+, Node 20+ and PostgreSQL (or Docker for the database).

```bash
cp .env.example .env                 # then edit values if needed
docker compose up -d                 # starts PostgreSQL (optional if you have your own)

cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload        # API on http://127.0.0.1:8000 (docs at /docs in development)
```

In a second terminal:

```bash
cd frontend
cp .env.example .env.local           # VITE_API_URL=http://127.0.0.1:8000
npm install
npm run dev                          # http://localhost:5173
```

To create a super administrator locally: `python -m app.cli create-admin --phone 08012345678 --name "Your Name"` (from `backend/`; it asks for the password).

### Tests and checks

```bash
cd backend && pytest                                  # uses a temporary SQLite file
TEST_DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/jagric_test pytest   # against PostgreSQL
cd frontend && npm run typecheck && npm run build
```

## Security summary
- Passwords hashed; JWT sign-in; sign-in failures never reveal whether a phone number exists.
- Every complaint, report and attachment endpoint checks the caller's role and jurisdiction (farmer owns it, officer is assigned, LGA admin's own LGA, state level sees all).
- Public tracking shows status only: no description, location, names or notes.
- Uploads are checked by file content (JPEG, PNG, WEBP, PDF), limited to 5 MB and 5 per complaint, and downloaded only through an authorised endpoint.
- Rate limits on sign-in, registration, tracking, AI and all writes; security headers; strict CORS; API docs disabled in production.
- CSV export neutralises spreadsheet formulas and is recorded in the audit log.
- No API keys in the frontend; secrets only in server environment variables.

## Location data
The Jigawa migration seeds 27 LGAs and 287 wards. Ward names were extracted from the Jigawa public INEC results archive at the pinned source commit recorded in `backend/app/data/jigawa_wards.json`. Please have the ministry confirm the list before launch.
