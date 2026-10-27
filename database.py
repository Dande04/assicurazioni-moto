import sqlite3
import os
from datetime import datetime, date

DB_PATH = os.getenv("DB_PATH", "insurance_bot.db")

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # Tabella Moto
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS bikes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        owner TEXT NOT NULL,
        policy_start TEXT NOT NULL,
        original_expiry TEXT NOT NULL,
        current_expiry TEXT NOT NULL,
        is_suspended INTEGER NOT NULL DEFAULT 0,
        current_suspension_start TEXT
    )
    """)

    # Tabella Storico Sospensioni
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS suspensions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        bike_id INTEGER NOT NULL,
        start_date TEXT NOT NULL,
        end_date TEXT NOT NULL,
        duration_days INTEGER NOT NULL,
        note TEXT,
        FOREIGN KEY (bike_id) REFERENCES bikes (id)
    )
    """)

    # Tabella Impostazioni Utente (periodo invernale preferito)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    )
    """)

    # Dati di default per periodo invernale: 20 Novembre -> 10 Marzo
    cursor.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('winter_start', '11-20')")
    cursor.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('winter_end', '03-10')")

    # Inizializzazione moto dell'utente se il DB è vuoto
    cursor.execute("SELECT COUNT(*) FROM bikes")
    count = cursor.fetchone()[0]

    if count == 0:
        # KTM dell'utente:
        # creata 05/09/2025, sospesa 28/11/2025, riattivata 10/03/2026, scadenza attuale 17/12/2026
        cursor.execute("""
        INSERT INTO bikes (id, name, owner, policy_start, original_expiry, current_expiry, is_suspended, current_suspension_start)
        VALUES (1, 'KTM', 'Tu', '2025-09-05', '2026-09-05', '2026-12-17', 0, NULL)
        """)

        # Storico stop KTM: dal 28/11/2025 al 10/03/2026 (102 giorni)
        cursor.execute("""
        INSERT INTO suspensions (bike_id, start_date, end_date, duration_days, note)
        VALUES (1, '2025-11-28', '2026-03-10', 102, 'Primo stop invernale 2025/2026')
        """)

        # Yamaha del babbo:
        # creata 01/07/2026, scadenza originale 01/07/2027, 0 stop effettuati
        cursor.execute("""
        INSERT INTO bikes (id, name, owner, policy_start, original_expiry, current_expiry, is_suspended, current_suspension_start)
        VALUES (2, 'Yamaha', 'Babbo', '2026-07-01', '2027-07-01', '2027-07-01', 0, NULL)
        """)

    conn.commit()
    conn.close()

def get_all_bikes():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM bikes ORDER BY id ASC")
    bikes = cursor.fetchall()
    conn.close()
    return bikes

def get_bike(bike_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM bikes WHERE id = ?", (bike_id,))
    bike = cursor.fetchone()
    conn.close()
    return bike

def get_suspensions(bike_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM suspensions WHERE bike_id = ? ORDER BY start_date ASC", (bike_id,))
    suspensions = cursor.fetchall()
    conn.close()
    return suspensions

def get_total_suspended_days(bike_id: int) -> int:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT SUM(duration_days) FROM suspensions WHERE bike_id = ?", (bike_id,))
    res = cursor.fetchone()[0]
    conn.close()
    return res if res else 0

def suspend_bike(bike_id: int, start_date_str: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    UPDATE bikes 
    SET is_suspended = 1, current_suspension_start = ? 
    WHERE id = ?
    """, (start_date_str, bike_id))
    conn.commit()
    conn.close()

def reactivate_bike(bike_id: int, end_date_str: str):
    bike = get_bike(bike_id)
    if not bike or not bike['is_suspended'] or not bike['current_suspension_start']:
        return None, "La moto non risulta attualmente sospesa."

    start_date = datetime.strptime(bike['current_suspension_start'], "%Y-%m-%d").date()
    end_date = datetime.strptime(end_date_str, "%Y-%m-%d").date()

    if end_date <= start_date:
        return None, "La data di riattivazione deve essere successiva a quella di sospensione."

    duration_days = (end_date - start_date).days

    # Aggiorna la scadenza attuale prolungandola dei giorni di stop
    current_expiry = datetime.strptime(bike['current_expiry'], "%Y-%m-%d").date()
    from datetime import timedelta
    new_expiry = current_expiry + timedelta(days=duration_days)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO suspensions (bike_id, start_date, end_date, duration_days, note)
    VALUES (?, ?, ?, ?, ?)
    """, (bike_id, bike['current_suspension_start'], end_date_str, duration_days, "Stop registrato da bot"))

    cursor.execute("""
    UPDATE bikes 
    SET is_suspended = 0, current_suspension_start = NULL, current_expiry = ? 
    WHERE id = ?
    """, (new_expiry.strftime("%Y-%m-%d"), bike_id))

    conn.commit()
    conn.close()
    return new_expiry, f"Moto riattivata con successo! Scadenza prorogata al {new_expiry.strftime('%d/%m/%Y')} (+{duration_days} giorni)."

def get_setting(key: str, default: str = "") -> str:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
    row = cursor.fetchone()
    conn.close()
    return row['value'] if row else default

def set_setting(key: str, value: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
    conn.commit()
    conn.close()
