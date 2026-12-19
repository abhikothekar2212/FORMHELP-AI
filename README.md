# FORMHELP AI — Stage 7: Local Account Authentication

This version removes Supabase completely. Registration, sign-in and sign-out use Flask sessions and password hashes stored in the project's local SQLite database (`formhelp.db`). The Stage 6 service catalogue, AI assistant, multilingual UI and individual-document checklist remain included.

## Run on Windows / VS Code

Open this `FORMHELP_AI_Stage7` folder in VS Code, then run these commands in the terminal:

```powershell
py --version
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe app.py
```

If `.env` already exists, do not overwrite it. Keep your existing `GROQ_API_KEY` and `GROQ_MODEL` values; add or update `SECRET_KEY` if needed. Open `http://127.0.0.1:5000`.

## Authentication

- Registration creates a local SQLite user account.
- Passwords are stored as secure Werkzeug password hashes, not plain text.
- Sign-in checks the local password hash.
- Sign-out clears the Flask session.
- No Supabase project, API key, email verification service or `requests` package is required.

## Existing data

Keep your existing `formhelp.db` file in this project folder if you want to preserve accounts and service data. Do not delete it. Existing local accounts continue to use the password they registered with.

## Important before public launch

This is local/prototype authentication. Before making the site public, use HTTPS, a strong unique `SECRET_KEY`, persistent database hosting, CSRF protection, rate limiting, secure cookie settings and a production-ready database. Do not ask users to share passwords, OTPs, Aadhaar scans or bank credentials with FORMHELP AI.

## Main routes

- `/` — homepage
- `/register` — create local account
- `/login` — sign in
- `/logout` — sign out
- `/dashboard` — personal dashboard
- `/services`, `/assistant`, `/checklist` — government service guides, AI assistant and document checklist

Always verify current scheme and document instructions on the relevant official government portal.


## Official-source document research (19 December 2026)

The service detail pages and Smart Document Checklist now display item-by-item document guidance from the official sources below. Alternatives are labelled **choose one**; conditional documents are labelled **only if applicable**. The checklist no longer treats every alternative as mandatory.

### Research coverage and important scope notes

- **MahaDBT:** This is a portal containing many separate schemes, not one scheme. Four scheme-specific tracks have been added where official scheme pages exposed document lists: Government of India Post-Matric Scholarship (SC / Neo-Buddhist), Rajarshi Chhatrapati Shahu Maharaj Shikshan Shulk Shishyavrutti (Technical Education), Vocational Education Maintenance Allowance, and Rajarshri Chhatrapati Shahu Maharaj Merit Scholarship (SC). Users must select the exact track. This is not an exhaustive catalogue of every MahaDBT scheme.
- **National Scholarship Portal:** OTR essentials are separated from documents that depend on the selected scholarship. NSP is a platform, not one scholarship.
- **Income, Caste and Age/Nationality/Domicile certificates:** Lists are based on the published Maharashtra Aaple Sarkar service checklists. Where the source says any-one, the UI labels alternatives accordingly.
- **NCS:** Registration identity options and profile document examples are taken from the NCS Jobseeker Handbook. Individual vacancies may ask for additional documents.
- **PM-JAY:** NHA privacy-policy examples are shown as possible beneficiary identity / relationship evidence, not a universal requirement to submit all examples. State beneficiary verification determines the exact evidence.
- **PM-KISAN:** The portal attributes and operational guidelines are reflected as details/records to keep ready; state land-record verification applies.
- **e-Shram:** Ministry FAQ essentials are Aadhaar and Aadhaar-linked mobile. A CSC/SSK biometric route is shown for people without linked mobile access. Income and education certificates are not represented as universal requirements.
- **Aadhaar:** The checklist is task-based (POI, POA, DOB, POR). Accepted document type must be checked against UIDAI's current list for that transaction.
- **Voter services:** The detailed list is specifically for new enrolment using Form 6; other voter services use different forms and evidence.
- **Passport Seva:** The site explains required document categories and case-specific conditions. The official Document Advisor remains necessary because fresh/re-issue, age and special circumstances change the accepted documents.
- **Senior Citizen Services:** The catalogue entry is a directory, not one scheme. Its list is explicitly basic preparation guidance; pension, healthcare and other benefits each need their own scheme-specific page.

### Official sources used

- MahaDBT scheme pages: https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData
- NSP OTR guidelines: https://scholarships.gov.in/otrapplication/ and NSP SOP: https://scholarships.gov.in/public/FAQ/NSP_SOP.pdf
- Maharashtra Income Certificate checklist: https://aaplesarkar.mahaonline.gov.in/pdf/Fees%2C%20Procedure%2C%20Checklist_Income%20Certificate.pdf
- Maharashtra Caste Certificate checklist: https://aaplesarkar.mahaonline.gov.in/pdf/Fees%2C%20Procedure%2C%20Checklist_Caste%20Certificate.pdf
- Maharashtra Age, Nationality and Domicile checklist: https://aaplesarkar.mahaonline.gov.in/pdf/Fees%2C%20Procedure%2C%20Checklist_Domicile%20Certificate.pdf
- Aaple Sarkar notified services: https://aaplesarkar.mahaonline.gov.in/en/CommonForm/CitizenServices_RTS
- NCS Jobseeker Handbook: https://www.ncs.gov.in/User_Manuals/Jobseeker%20Handbook.pdf
- PM-JAY NHA privacy policy: https://beneficiary.nha.gov.in/nha/NHA-data-privacy-policy.html
- PM-KISAN operational guidelines: https://pmkisan.gov.in/Documents/RevisedPM-KISANOperationalGuidelines%28English%29.pdf
- e-Shram Ministry FAQ: https://eshram.gov.in/faqs
- UIDAI online services and supporting documents: https://uidai.gov.in/en/aadhaar-online-services
- ECI Form 6: https://voters.eci.gov.in/formspdf/Form_6_English.pdf
- Passport Seva Document Advisor: https://services1.passportindia.gov.in/psp/docAdvisor/attachmentAdvFreshInp

**Accuracy note:** Official lists can change, and some portals generate requirements only after the applicant chooses a specific scheme, category, age group, course or application type. FORMHELP AI displays the researched guidance in-page, labels uncertainty and links to the source for verification. Do not describe any generic guide as the complete universal requirement for every scheme. Review the sources regularly before public launch.

## Stage 8 — Free deployment (Render + Neon)

This version supports both local SQLite development and PostgreSQL in production. Set `DATABASE_URL` to a Neon PostgreSQL connection string to enable PostgreSQL. Keep the connection string private.

### Local development

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Without `DATABASE_URL`, the app continues to use local `formhelp.db`.

### Neon database

1. Create a free project at Neon and create/open its database.
2. Copy the pooled PostgreSQL connection string (it begins with `postgresql://`).
3. In Render, add it as the `DATABASE_URL` environment variable. Do not commit it to GitHub.
4. Add `SECRET_KEY`, `GROQ_API_KEY`, and `GROQ_MODEL` as Render environment variables.

### Optional local data migration

If you have an existing local `formhelp.db` and want to preserve its users and service rows, put that file beside `migrate_sqlite_to_postgres.py`, set `DATABASE_URL` in your terminal, install requirements, then run:

```powershell
py migrate_sqlite_to_postgres.py
```

The migration copies existing password hashes, so existing local passwords remain usable. Back up `formhelp.db` before migration. Do not run the migration repeatedly unless you intend to update matching records.

### Render

1. Push this project to a GitHub repository (do not upload `.env`, `formhelp.db`, or secrets).
2. In Render, create a **New + → Blueprint** or **Web Service** connected to the repository.
3. For a manual Web Service use build command `pip install -r requirements.txt` and start command `gunicorn app:app --workers 2 --threads 4 --timeout 120`.
4. Add the environment variables listed above. `render.yaml` is included as a deployment reference.
5. Deploy and test registration, login, service pages, checklists and AI.

Free hosting has sleep/usage limits and free-tier terms can change. This project does not include a custom domain; use the free `onrender.com` address.


## Expanded scheme catalogue (25 entries)
This release adds 12 priority scheme guides alongside the original 13:
- Mukhyamantri Majhi Ladki Bahin Yojana
- Sanjay Gandhi Niradhar Anudan Yojana
- Shravanbal Seva Rajya Nivruttivetan Yojana
- Ramai Awas Gharkul Yojana
- Shabari Adivasi Gharkul Yojana
- Dr. Babasaheb Ambedkar Krushi Swavalamban Yojana
- Birsa Munda Krushi Kranti Yojana
- Bhausaheb Fundkar Falbaag Lagvad Yojana
- Pradhan Mantri Fasal Bima Yojana
- Pradhan Mantri Awas Yojana – Urban 2.0
- Lek Ladki Yojana
- Chief Minister Employment Generation Programme (CMEGP)

The database seeding now inserts newly added service slugs on an existing deployment without overwriting existing service rows or user accounts. New scheme document lists are starter preparation checklists, not universal mandatory lists. Applicants must confirm exact eligibility, documents, deadlines and application availability with the linked government authority.
