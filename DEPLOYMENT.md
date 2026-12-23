# Idea Bridge — Production Deployment Guide (MCS, NUST)

Idea Bridge is host-agnostic and runs cleanly on **Streamlit Community Cloud**, **Hugging Face Spaces**, **Render**, **Railway**, or an **MCS NUST server**. Follow these 5 steps to go live in ~5 minutes with persistent student accounts, Google Sign-In, locked Admin access, and automatic daily job-market refreshes.

---

## Step 1 · Push a Clean Repository to GitHub

Your `.gitignore` already excludes `private_data/*`, `pathfinder.db`, `.env`, `.streamlit/secrets.toml`, and embedding caches so **zero student PII or secrets** ever leave your machine.

Verify before pushing:
```bash
git status
python scripts/validate_data.py
pytest -q
```
Then push to a GitHub repository (public or private).

---

## Step 2 · Create a Free Persistent PostgreSQL Database (2 minutes)

Cloud containers reset their local filesystem on redeploy, so student registrations, saved items, courses, and job applications must live in PostgreSQL rather than local SQLite.

1. Create a free project on **[Neon](https://neon.tech)** or **[Supabase](https://supabase.com)**.
2. Copy the PostgreSQL connection string (`postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require`).
3. Save it as **`DATABASE_URL`** in Step 4.

Idea Bridge detects `DATABASE_URL` automatically, creates all tables on first boot, seeds demo profiles safely without overwriting real accounts, and auto-reconnects after serverless idle sleep.

---

## Step 3 · Enable Real Google Sign-In (2 minutes)

1. Open [Google Cloud Console → Credentials](https://console.cloud.google.com/apis/credentials).
2. Configure the **OAuth Consent Screen** (External, add your app name `Idea Bridge` and scopes `openid`, `email`, `profile`).
3. Click **Create Credentials → OAuth client ID → Web application**.
4. Under **Authorized redirect URIs**, add:
   - `http://localhost:8501` (for local testing)
   - `https://YOUR-LIVE-APP-URL` (exact URL of your deployed app, no trailing slash unless required)
5. Copy **`GOOGLE_CLIENT_ID`** and **`GOOGLE_CLIENT_SECRET`** for Step 4.

---

## Step 4 · Deploy & Configure Secrets

Pick any host below and add the environment variables / secrets from [`.streamlit/secrets.toml.example`](.streamlit/secrets.toml.example):

### Required Production Secrets
| Key | Recommended Live Value | Purpose |
|---|---|---|
| `DATABASE_URL` | `postgresql://...?sslmode=require` | Persistent cloud database for student accounts & records |
| `IDEA_BRIDGE_ADMIN_PASSWORD` | Strong secret password only you know | Locks Admin sign-in & catalog editing |
| `IDEA_BRIDGE_HIDE_DEMO_ADMIN` | `1` | Removes `admin_demo` from the 1-click demo dropdown |
| `IDEA_BRIDGE_HIDE_DEMO_USERS` | `0` *(or `1` to hide demos too)* | Keeps demo student previews in the discreet expander |
| `GOOGLE_CLIENT_ID` | `...apps.googleusercontent.com` | Real Google Sign-In button |
| `GOOGLE_CLIENT_SECRET` | `GOCSPX-...` | Google OAuth token exchange |
| `GOOGLE_REDIRECT_URI` | `https://your-live-url` | Must match Google Cloud Console exactly |

### Option A — Streamlit Community Cloud (Fastest, Free)
1. Go to [share.streamlit.io](https://share.streamlit.io) → **New app**.
2. Select your GitHub repo, branch (`main`), and main file `app.py`.
3. Click **Advanced settings → Python 3.11**, paste your TOML secrets (matching `.streamlit/secrets.toml.example`), and click **Deploy**.

### Option B — Hugging Face Spaces (Free, 16 GB RAM — supports Semantic Search too!)
1. Create a new **Streamlit** Space on [huggingface.co/spaces](https://huggingface.co/spaces) and connect your repo.
2. Add the keys above under **Settings → Variables and secrets**.
3. Optional: If you want `all-MiniLM-L6-v2` semantic search in the cloud, add `sentence-transformers>=2.2` to `requirements.txt` (HF Spaces has 16 GB RAM).

### Option C — Render / Railway / MCS Server
- **Build command:** `pip install -r requirements.txt`
- **Start command:** `streamlit run app.py --server.port $PORT --server.address 0.0.0.0 --server.headless true`
- Add the same keys above as Environment Variables.

---

## Step 5 · Post-Launch Verification Checklist

Once your live URL opens:
1. **Landing & Auth:** Verify the custom Idea Bridge logo, centered `Sign In / Sign Up →` bubble, and official Google `G` button appear cleanly.
2. **Admin Lock:** Open the discreet Demo expander → confirm `admin_demo` is **hidden** and Admin sign-in requires your `IDEA_BRIDGE_ADMIN_PASSWORD`.
3. **Persistent Database:** Sign in as Admin → **Overview** (or **About & Data**) → confirm the database status shows **`PostgreSQL (Cloud Persistent)`**.
4. **Student Account Persistence:** Register a test account (or sign in with Google), add a skill/course, refresh the page, and verify it persists.
5. **Automated Daily Market Refresh:** In GitHub → **Actions** tab → enable **Daily Live Market Refresh** (`.github/workflows/refresh_market.yml`) and click **Run workflow** once to test automatic daily updates at 09:00 AM PKT.
