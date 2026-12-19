"""One-time migration of local formhelp.db data into Neon PostgreSQL.
Run from the project folder after setting DATABASE_URL:
  py migrate_sqlite_to_postgres.py
"""
import os
import sqlite3
import sys
import psycopg2
from psycopg2.extras import execute_values

url = os.getenv("DATABASE_URL")
if not url:
    raise SystemExit("DATABASE_URL is missing. Set it in your environment before running migration.")
source = os.path.join(os.path.dirname(__file__), "formhelp.db")
if not os.path.exists(source):
    raise SystemExit("formhelp.db was not found. Put your existing database beside this script.")

src = sqlite3.connect(source)
src.row_factory = sqlite3.Row
conn = psycopg2.connect(url, sslmode="require")
try:
    with conn, conn.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS users (id BIGSERIAL PRIMARY KEY, full_name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)")
        cur.execute("CREATE TABLE IF NOT EXISTS services (id BIGSERIAL PRIMARY KEY, slug TEXT NOT NULL UNIQUE, title TEXT NOT NULL, category TEXT NOT NULL, summary TEXT NOT NULL, eligibility TEXT NOT NULL, documents TEXT NOT NULL, steps TEXT NOT NULL, official_url TEXT NOT NULL, region TEXT NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)")
        users = src.execute("SELECT id,full_name,email,password_hash,created_at FROM users").fetchall()
        for row in users:
            cur.execute("INSERT INTO users (id,full_name,email,password_hash,created_at) VALUES (%s,%s,%s,%s,%s) ON CONFLICT (email) DO UPDATE SET full_name=EXCLUDED.full_name,password_hash=EXCLUDED.password_hash", tuple(row))
        services = src.execute("SELECT id,slug,title,category,summary,eligibility,documents,steps,official_url,region,updated_at FROM services").fetchall()
        for row in services:
            cur.execute("INSERT INTO services (id,slug,title,category,summary,eligibility,documents,steps,official_url,region,updated_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (slug) DO UPDATE SET title=EXCLUDED.title,category=EXCLUDED.category,summary=EXCLUDED.summary,eligibility=EXCLUDED.eligibility,documents=EXCLUDED.documents,steps=EXCLUDED.steps,official_url=EXCLUDED.official_url,region=EXCLUDED.region,updated_at=EXCLUDED.updated_at", tuple(row))
        cur.execute("SELECT setval(pg_get_serial_sequence('users','id'), GREATEST(COALESCE((SELECT MAX(id) FROM users),1),1), true)")
        cur.execute("SELECT setval(pg_get_serial_sequence('services','id'), GREATEST(COALESCE((SELECT MAX(id) FROM services),1),1), true)")
    print(f"Migration complete: {len(users)} user records and {len(services)} service records copied.")
finally:
    src.close()
    conn.close()
