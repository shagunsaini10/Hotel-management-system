import sqlite3
from pathlib import Path
from datetime import datetime, timedelta

DB_PATH = Path(__file__).resolve().parent / "hotel.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    conn = get_connection()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_number TEXT UNIQUE NOT NULL,
            room_type TEXT NOT NULL CHECK (room_type IN ('Single', 'Double', 'Deluxe', 'Suite')),
            floor INTEGER NOT NULL DEFAULT 1,
            base_rate REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'Available' CHECK (status IN ('Available', 'Occupied', 'Maintenance')),
            amenities TEXT NOT NULL DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            phone TEXT NOT NULL,
            client_type TEXT NOT NULL CHECK (client_type IN ('Individual', 'Corporate')),
            company_name TEXT DEFAULT '',
            tax_id TEXT DEFAULT '',
            discount_rate REAL NOT NULL DEFAULT 0.0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_id INTEGER NOT NULL,
            customer_id INTEGER NOT NULL,
            check_in TEXT NOT NULL,
            check_out TEXT NOT NULL,
            nights INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Confirmed' CHECK (status IN ('Confirmed', 'Checked-In', 'Checked-Out', 'Cancelled')),
            notes TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (room_id) REFERENCES rooms(id),
            FOREIGN KEY (customer_id) REFERENCES customers(id)
        );

        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id INTEGER UNIQUE NOT NULL,
            invoice_number TEXT UNIQUE NOT NULL,
            base_rent REAL NOT NULL,
            discount_amount REAL NOT NULL DEFAULT 0.0,
            tax_amount REAL NOT NULL DEFAULT 0.0,
            extra_charges REAL NOT NULL DEFAULT 0.0,
            total_amount REAL NOT NULL,
            payment_status TEXT NOT NULL DEFAULT 'Pending' CHECK (payment_status IN ('Pending', 'Paid', 'Overdue')),
            billing_cycle TEXT NOT NULL DEFAULT 'Per-Stay' CHECK (billing_cycle IN ('Per-Stay', 'Monthly-Corporate')),
            issued_at TEXT NOT NULL,
            paid_at TEXT DEFAULT NULL,
            FOREIGN KEY (booking_id) REFERENCES bookings(id)
        );
        """
    )

    # Seed initial data if empty
    if cur.execute("SELECT COUNT(*) FROM rooms").fetchone()[0] == 0:
        rooms = [
            ("101", "Single", 1, 85.0, "Available", "Wi-Fi, TV, AC"),
            ("102", "Single", 1, 85.0, "Occupied", "Wi-Fi, TV, AC"),
            ("103", "Double", 1, 130.0, "Available", "Wi-Fi, TV, AC, Mini-Bar"),
            ("201", "Double", 2, 135.0, "Available", "Wi-Fi, TV, AC, Balcony"),
            ("202", "Deluxe", 2, 210.0, "Occupied", "Wi-Fi, Smart TV, AC, King Bed, City View"),
            ("203", "Deluxe", 2, 210.0, "Maintenance", "Wi-Fi, Smart TV, AC, King Bed"),
            ("301", "Suite", 3, 360.0, "Available", "Wi-Fi, Smart TV, Jacuzzi, Lounge, Kitchenette"),
            ("302", "Suite", 3, 380.0, "Available", "Wi-Fi, Smart TV, Jacuzzi, Panoramic View"),
        ]
        cur.executemany(
            "INSERT INTO rooms (room_number, room_type, floor, base_rate, status, amenities) VALUES (?, ?, ?, ?, ?, ?)",
            rooms,
        )

    if cur.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 0:
        now = datetime.utcnow().isoformat(timespec="seconds")
        customers = [
            ("Aarav Sharma", "aarav.sharma@example.com", "+91-9876543210", "Individual", "", "", 0.0, now),
            ("Priya Nair", "priya.nair@example.com", "+91-9811223344", "Individual", "", "", 0.0, now),
            ("Vikram Mehta", "vikram@techcorp.io", "+91-9900112233", "Corporate", "TechCorp Solutions", "GSTIN29ABCDE1234F1Z5", 15.0, now),
            ("Elena Rostova", "elena@globalfin.com", "+1-415-555-0192", "Corporate", "GlobalFin Partners", "US-TAX-884920", 20.0, now),
        ]
        cur.executemany(
            """
            INSERT INTO customers (name, email, phone, client_type, company_name, tax_id, discount_rate, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            customers,
        )

    if cur.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 0:
        today = datetime.utcnow().date()
        now = datetime.utcnow().isoformat(timespec="seconds")

        # Booking 1: Individual client in room 102 (Occupied)
        b1_in = (today - timedelta(days=2)).isoformat()
        b1_out = (today + timedelta(days=1)).isoformat()
        cur.execute(
            "INSERT INTO bookings (room_id, customer_id, check_in, check_out, nights, status, notes, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (2, 1, b1_in, b1_out, 3, "Checked-In", "Early check-in requested", now),
        )
        b1_id = cur.lastrowid
        base1 = 85.0 * 3
        tax1 = round(base1 * 0.12, 2)
        cur.execute(
            """
            INSERT INTO invoices (booking_id, invoice_number, base_rent, discount_amount, tax_amount, extra_charges, total_amount, payment_status, billing_cycle, issued_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (b1_id, f"INV-{b1_id:04d}", base1, 0.0, tax1, 15.0, round(base1 + tax1 + 15.0, 2), "Pending", "Per-Stay", now),
        )

        # Booking 2: Corporate client in room 202 (Occupied)
        b2_in = (today - timedelta(days=1)).isoformat()
        b2_out = (today + timedelta(days=4)).isoformat()
        cur.execute(
            "INSERT INTO bookings (room_id, customer_id, check_in, check_out, nights, status, notes, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (5, 3, b2_in, b2_out, 5, "Checked-In", "Corporate account - TechCorp Solutions", now),
        )
        b2_id = cur.lastrowid
        base2 = 210.0 * 5
        disc2 = round(base2 * 0.15, 2)
        tax2 = round((base2 - disc2) * 0.12, 2)
        cur.execute(
            """
            INSERT INTO invoices (booking_id, invoice_number, base_rent, discount_amount, tax_amount, extra_charges, total_amount, payment_status, billing_cycle, issued_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (b2_id, f"INV-{b2_id:04d}", base2, disc2, tax2, 0.0, round(base2 - disc2 + tax2, 2), "Pending", "Monthly-Corporate", now),
        )

    conn.commit()
    conn.close()


def calculate_rent(base_rate: float, nights: int, client_type: str, discount_rate: float, extra_charges: float = 0.0) -> dict:
    """Automated rent calculation for Individual and Corporate clients."""
    nights = max(1, nights)
    base_rent = round(base_rate * nights, 2)

    effective_discount_rate = discount_rate if client_type == "Corporate" else 0.0
    discount_amount = round(base_rent * (effective_discount_rate / 100.0), 2)
    taxable_amount = base_rent - discount_amount
    tax_amount = round(taxable_amount * 0.12, 2)  # 12% GST/Hotel Tax
    total_amount = round(taxable_amount + tax_amount + extra_charges, 2)
    billing_cycle = "Monthly-Corporate" if client_type == "Corporate" else "Per-Stay"

    return {
        "nights": nights,
        "base_rent": base_rent,
        "discount_rate": effective_discount_rate,
        "discount_amount": discount_amount,
        "tax_amount": tax_amount,
        "extra_charges": round(extra_charges, 2),
        "total_amount": total_amount,
        "billing_cycle": billing_cycle,
    }
