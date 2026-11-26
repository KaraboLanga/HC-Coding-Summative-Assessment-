"""Database helpers shared by every module: connection, run(), tables and passwords."""
import hashlib
import os
import secrets
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = BASE_DIR / "clinic.db"


def db():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def run(sql, params=(), fetch="all"):
    """Run one SQL statement. fetch: all | one | id (new row id) | count (rows changed)."""
    connection = db()
    try:
        cursor = connection.execute(sql, params)
        connection.commit()
        if fetch == "all":
            return [dict(row) for row in cursor.fetchall()]
        if fetch == "one":
            row = cursor.fetchone()
            return dict(row) if row else None
        return cursor.lastrowid if fetch == "id" else cursor.rowcount
    finally:
        connection.close()


def add_column(table, column, definition):
    if column not in [row["name"] for row in run(f"PRAGMA table_info({table})")]:
        run(f"ALTER TABLE {table} ADD COLUMN {column} {definition}", fetch="count")


def hash_password(password):
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120000).hex()
    return f"{salt}:${digest}"


def verify_password(password, stored_hash):
    try:
        salt, digest = stored_hash.split(":", 1)
    except (AttributeError, ValueError):
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120000).hex()
    return secrets.compare_digest(candidate, digest.lstrip("$"))


def initialize_database():
    run("""CREATE TABLE IF NOT EXISTS patients (
        id INTEGER PRIMARY KEY AUTOINCREMENT, patient_id TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL, age INTEGER, gender TEXT, contact_info TEXT,
        created_at TEXT NOT NULL)""", fetch="count")
    run("""CREATE TABLE IF NOT EXISTS appointments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id TEXT NOT NULL REFERENCES patients(patient_id),
        appointment_date TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
        created_at TEXT NOT NULL)""", fetch="count")
    run("""CREATE TABLE IF NOT EXISTS staff_accounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL)""", fetch="count")
    run("""CREATE TABLE IF NOT EXISTS medical_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id TEXT NOT NULL REFERENCES patients(patient_id), record_type TEXT NOT NULL,
        details TEXT, medication TEXT, dosage TEXT, instructions TEXT,
        weight REAL, height REAL, heart_rate REAL, referred_to TEXT,
        author TEXT NOT NULL, author_role TEXT NOT NULL, created_at TEXT NOT NULL)""", fetch="count")
    run("""CREATE TABLE IF NOT EXISTS feedback (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        appointment_id INTEGER NOT NULL UNIQUE REFERENCES appointments(id),
        patient_id TEXT NOT NULL REFERENCES patients(patient_id),
        wait_time TEXT NOT NULL, satisfied INTEGER NOT NULL, staff_courtesy INTEGER NOT NULL,
        explained_clearly INTEGER NOT NULL, comments TEXT, created_at TEXT NOT NULL)""", fetch="count")

    # Columns added later (safe to run on an older clinic.db)
    add_column("patients", "id_number", "TEXT")
    add_column("patients", "contact_number", "TEXT")
    add_column("patients", "address", "TEXT")
    add_column("patients", "password_hash", "TEXT")
    add_column("staff_accounts", "role", "TEXT NOT NULL DEFAULT 'receptionist'")
    add_column("appointments", "appointment_time", "TEXT NOT NULL DEFAULT ''")
    add_column("appointments", "doctor", "TEXT NOT NULL DEFAULT ''")
    run("CREATE UNIQUE INDEX IF NOT EXISTS idx_patient_id_number ON patients(id_number)", fetch="count")
    # Database-level protection against double booking (cancelled slots can be reused)
    run("""CREATE UNIQUE INDEX IF NOT EXISTS idx_doctor_slot ON appointments
           (doctor, appointment_date, appointment_time) WHERE status != 'cancelled'""", fetch="count")
    run("""CREATE UNIQUE INDEX IF NOT EXISTS idx_patient_slot ON appointments
           (patient_id, appointment_date, appointment_time) WHERE status != 'cancelled'""", fetch="count")

    username = os.getenv("CLINIC_STAFF_USER", "admin")
    password = os.getenv("CLINIC_STAFF_PASSWORD", "change-me-now")
    if not run("SELECT 1 FROM staff_accounts WHERE username = ?", (username,), "one"):
        run("INSERT INTO staff_accounts (username, password_hash, role) VALUES (?, ?, 'admin')",
            (username, hash_password(password)), "count")
    run("UPDATE staff_accounts SET role = 'admin' WHERE username = ?", (username,), "count")
