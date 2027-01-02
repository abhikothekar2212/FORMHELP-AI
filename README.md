# FORMHELP AI — Maharashtra Government Scheme Directory

An independent public-information website explaining government schemes, eligibility, benefits, possible documents and application steps in simple language. It includes searchable scheme cards, individual document checklists, English/Hindi/Marathi translation and a Groq-powered AI assistant.

## Included in this ZIP
- Existing FORMHELP AI pages and features retained.
- Expanded directory with Maharashtra schemes and major Central Government programmes available to Maharashtra residents.
- Additive database seeding: missing scheme records are added without overwriting existing accounts or scheme records.
- Search includes document and application-step text.
- Item-by-item checklist for new entries; possible documents are clearly marked for official verification.
- Optional Neon PostgreSQL support via `DATABASE_URL`; local development uses SQLite when it is blank.
- Render/Gunicorn deployment files.
- Fixed Jinja dictionary `.items` template collision.
- No real `.env` credentials are included.

## Run locally (Windows / VS Code)
1. Extract ZIP and open `FORMHELP_AI_Stage1` in VS Code.
2. Run:
```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```
3. Add your own `GROQ_API_KEY`, supported `GROQ_MODEL` and a strong `SECRET_KEY` to `.env`. Leave `DATABASE_URL` blank for SQLite or set your Neon PostgreSQL connection string.
4. Run ` .\.venv\Scripts\python.exe app.py ` and open `http://127.0.0.1:5000`.

## Neon and Render deployment
The app uses Neon automatically when `DATABASE_URL` starts with `postgresql://` or `postgres://`; otherwise it uses `formhelp.db`. On startup, it creates tables and inserts only missing scheme rows. Existing accounts and rows are not overwritten.

Render build command: `pip install -r requirements.txt`
Render start command: `gunicorn app:app --workers 2 --threads 4 --timeout 120`
Set `SECRET_KEY`, `DATABASE_URL`, `GROQ_API_KEY`, `GROQ_MODEL`, and `FLASK_DEBUG=0` in Render Environment settings. Keep credentials private; never commit `.env`. Rotate any credential that was exposed.

## Catalogue accuracy and scope
This is an expanded catalogue, not a certified exhaustive list of every active, dormant, district-specific or department-specific benefit. Maharashtra's official MahaScheme portal is a multi-department discovery directory; MahaDBT availability can vary by financial year, department and application window. Some entries are umbrella programmes, directories or certificate services rather than one benefit.

For every scheme, verify current eligibility, benefit amount, deadline, application window, document checklist and status with the linked official source. Newly added entries use cautious introductory guidance; where exact document requirements vary, the checklist is labelled as possible preparation items rather than a universal mandatory list.

## Official discovery sources
- MahaScheme: https://mahaschemes.maharashtra.gov.in/
- MahaDBT: https://mahadbt.maharashtra.gov.in/
- MahaDBT scheme directory: https://mahadbt2dashboard.maharashtra.gov.in/dashboard/schemes
- Maharashtra Women & Child Development: https://womenchild.maharashtra.gov.in/en/
- Maharashtra Social Justice & Special Assistance: https://sjsa.maharashtra.gov.in/en/
- Maharashtra Agriculture Department: https://krishi.maharashtra.gov.in/
- Aaple Sarkar: https://aaplesarkar.mahaonline.gov.in/
- myScheme Maharashtra: https://www.myscheme.gov.in/search/state/Maharashtra

## Security
Never ask users to share OTPs, passwords, full bank details or identity-document scans in AI chat. Use HTTPS and a strong production `SECRET_KEY`. FORMHELP AI is an independent guide; it does not submit applications or make eligibility decisions.


## Updated UI and welcome introduction
The homepage now includes a first-visit, full-screen welcome introduction. Visitors can enter or skip it, and the choice is stored in their browser so it does not repeat on every visit. The refreshed visual system improves spacing, cards, navigation, typography, responsive layouts and shared styling across the website.


## Password recovery email configuration

The Forgot password flow uses a signed, single-purpose reset link that expires after 30 minutes. To send reset emails in production, configure these environment variables in Render (or your local `.env`):

- `SMTP_HOST` — your email provider's SMTP host
- `SMTP_PORT` — usually `587` for STARTTLS
- `SMTP_USERNAME` — SMTP account username
- `SMTP_PASSWORD` — SMTP password or provider app password (never commit this value)
- `SMTP_FROM` — verified sender email address

For Gmail, use Google's app-password feature where available; do not use your normal account password. If SMTP is not configured, the site will show an error when a reset email is requested. The app does not use Supabase for password recovery.


## Password recovery (no email/SMTP required)
The Forgot Password page uses a server-validated arithmetic CAPTCHA and records a pending request in `password_recovery_requests`. The CAPTCHA only slows automated submissions; it does not prove account ownership. An administrator must verify the requester through a trusted channel before changing the password.

After verification, run `py admin_reset_password.py` from the project folder (or `python admin_reset_password.py` in the deployment environment), enter the verified account email, and set a new password. The utility updates the password hash and marks pending requests for that email as completed. Do not expose the database or ask users to send passwords/OTPs. No SMTP environment variables are required.
