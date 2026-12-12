import json
import mimetypes
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from db import calculate_rent, get_connection, init_db

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


class HotelAPIHandler(BaseHTTPRequestHandler):
    def _send_json(self, data: object, status: int = 200) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw)

    def _serve_static(self, req_path: str) -> None:
        if req_path == "/" or req_path == "":
            req_path = "/index.html"
        file_path = (FRONTEND_DIR / req_path.lstrip("/")).resolve()
        if not str(file_path).startswith(str(FRONTEND_DIR.resolve())) or not file_path.is_file():
            self.send_error(404, "File not found")
            return
        mime_type, _ = mimetypes.guess_type(str(file_path))
        content = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime_type or "application/octet-stream")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if not path.startswith("/api/"):
            self._serve_static(path)
            return

        conn = get_connection()
        try:
            if path == "/api/dashboard":
                total_rooms = conn.execute("SELECT COUNT(*) FROM rooms").fetchone()[0]
                occupied_rooms = conn.execute("SELECT COUNT(*) FROM rooms WHERE status = 'Occupied'").fetchone()[0]
                available_rooms = conn.execute("SELECT COUNT(*) FROM rooms WHERE status = 'Available'").fetchone()[0]
                total_customers = conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
                corporate_customers = conn.execute("SELECT COUNT(*) FROM customers WHERE client_type = 'Corporate'").fetchone()[0]
                active_bookings = conn.execute("SELECT COUNT(*) FROM bookings WHERE status IN ('Confirmed', 'Checked-In')").fetchone()[0]
                paid_revenue = conn.execute("SELECT COALESCE(SUM(total_amount), 0) FROM invoices WHERE payment_status = 'Paid'").fetchone()[0]
                pending_revenue = conn.execute("SELECT COALESCE(SUM(total_amount), 0) FROM invoices WHERE payment_status = 'Pending'").fetchone()[0]

                self._send_json({
                    "total_rooms": total_rooms,
                    "occupied_rooms": occupied_rooms,
                    "available_rooms": available_rooms,
                    "occupancy_rate": round((occupied_rooms / total_rooms) * 100, 1) if total_rooms else 0,
                    "total_customers": total_customers,
                    "corporate_customers": corporate_customers,
                    "individual_customers": total_customers - corporate_customers,
                    "active_bookings": active_bookings,
                    "paid_revenue": round(paid_revenue, 2),
                    "pending_revenue": round(pending_revenue, 2),
                })

            elif path == "/api/rooms":
                rows = [dict(r) for r in conn.execute("SELECT * FROM rooms ORDER BY room_number").fetchall()]
                self._send_json(rows)

            elif path == "/api/customers":
                rows = [dict(r) for r in conn.execute("SELECT * FROM customers ORDER BY id DESC").fetchall()]
                self._send_json(rows)

            elif path == "/api/bookings":
                query = """
                    SELECT b.*, r.room_number, r.room_type, r.base_rate,
                           c.name AS customer_name, c.client_type, c.company_name,
                           i.invoice_number, i.total_amount, i.payment_status
                    FROM bookings b
                    JOIN rooms r ON b.room_id = r.id
                    JOIN customers c ON b.customer_id = c.id
                    LEFT JOIN invoices i ON i.booking_id = b.id
                    ORDER BY b.id DESC
                """
                rows = [dict(r) for r in conn.execute(query).fetchall()]
                self._send_json(rows)

            elif path == "/api/billing":
                query = """
                    SELECT i.*, b.check_in, b.check_out, b.nights, b.status AS booking_status,
                           r.room_number, r.room_type, r.base_rate,
                           c.name AS customer_name, c.client_type, c.company_name, c.tax_id, c.discount_rate
                    FROM invoices i
                    JOIN bookings b ON i.booking_id = b.id
                    JOIN rooms r ON b.room_id = r.id
                    JOIN customers c ON b.customer_id = c.id
                    ORDER BY i.id DESC
                """
                rows = [dict(r) for r in conn.execute(query).fetchall()]
                self._send_json(rows)

            elif path == "/api/rent-preview":
                qs = parse_qs(parsed.query)
                room_id = int(qs.get("room_id", [0])[0])
                customer_id = int(qs.get("customer_id", [0])[0])
                nights = int(qs.get("nights", [1])[0])
                extra = float(qs.get("extra_charges", [0])[0])

                room = conn.execute("SELECT base_rate FROM rooms WHERE id = ?", (room_id,)).fetchone()
                customer = conn.execute("SELECT client_type, discount_rate FROM customers WHERE id = ?", (customer_id,)).fetchone()
                if not room or not customer:
                    self._send_json({"error": "Invalid room or customer"}, 400)
                    return
                calc = calculate_rent(room["base_rate"], nights, customer["client_type"], customer["discount_rate"], extra)
                self._send_json(calc)

            else:
                self._send_json({"error": "Endpoint not found"}, 404)
        finally:
            conn.close()

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        data = self._read_json()
        conn = get_connection()
        try:
            if path == "/api/rooms":
                conn.execute(
                    "INSERT INTO rooms (room_number, room_type, floor, base_rate, status, amenities) VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        data["room_number"],
                        data["room_type"],
                        int(data.get("floor", 1)),
                        float(data["base_rate"]),
                        data.get("status", "Available"),
                        data.get("amenities", ""),
                    ),
                )
                conn.commit()
                self._send_json({"message": "Room created"}, 201)

            elif path == "/api/customers":
                now = datetime.utcnow().isoformat(timespec="seconds")
                client_type = data.get("client_type", "Individual")
                discount = float(data.get("discount_rate", 15.0 if client_type == "Corporate" else 0.0))
                if client_type == "Individual":
                    discount = 0.0
                conn.execute(
                    """
                    INSERT INTO customers (name, email, phone, client_type, company_name, tax_id, discount_rate, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        data["name"],
                        data["email"],
                        data["phone"],
                        client_type,
                        data.get("company_name", ""),
                        data.get("tax_id", ""),
                        discount,
                        now,
                    ),
                )
                conn.commit()
                self._send_json({"message": "Customer created"}, 201)

            elif path == "/api/bookings":
                room_id = int(data["room_id"])
                customer_id = int(data["customer_id"])
                check_in = data["check_in"]
                check_out = data["check_out"]
                extra_charges = float(data.get("extra_charges", 0.0))

                d_in = datetime.fromisoformat(check_in).date()
                d_out = datetime.fromisoformat(check_out).date()
                nights = max(1, (d_out - d_in).days)

                room = conn.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone()
                customer = conn.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
                if not room or not customer:
                    self._send_json({"error": "Room or customer not found"}, 404)
                    return

                now = datetime.utcnow().isoformat(timespec="seconds")
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO bookings (room_id, customer_id, check_in, check_out, nights, status, notes, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (room_id, customer_id, check_in, check_out, nights, "Checked-In", data.get("notes", ""), now),
                )
                booking_id = cur.lastrowid

                # Mark room as Occupied
                cur.execute("UPDATE rooms SET status = 'Occupied' WHERE id = ?", (room_id,))

                # Automated rent & invoice generation
                rent = calculate_rent(room["base_rate"], nights, customer["client_type"], customer["discount_rate"], extra_charges)
                cur.execute(
                    """
                    INSERT INTO invoices (booking_id, invoice_number, base_rent, discount_amount, tax_amount, extra_charges, total_amount, payment_status, billing_cycle, issued_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        booking_id,
                        f"INV-{booking_id:04d}",
                        rent["base_rent"],
                        rent["discount_amount"],
                        rent["tax_amount"],
                        rent["extra_charges"],
                        rent["total_amount"],
                        "Pending",
                        rent["billing_cycle"],
                        now,
                    ),
                )
                conn.commit()
                self._send_json({"message": "Booking created", "booking_id": booking_id, "rent": rent}, 201)

            else:
                self._send_json({"error": "Endpoint not found"}, 404)
        except Exception as exc:
            conn.rollback()
            self._send_json({"error": str(exc)}, 400)
        finally:
            conn.close()

    def do_PATCH(self) -> None:
        path = urlparse(self.path).path
        data = self._read_json()
        conn = get_connection()
        try:
            if path.startswith("/api/rooms/"):
                room_id = int(path.split("/")[-1])
                conn.execute("UPDATE rooms SET status = ? WHERE id = ?", (data["status"], room_id))
                conn.commit()
                self._send_json({"message": "Room status updated"})

            elif path.startswith("/api/bookings/") and path.endswith("/checkout"):
                booking_id = int(path.split("/")[-2])
                booking = conn.execute("SELECT room_id FROM bookings WHERE id = ?", (booking_id,)).fetchone()
                if not booking:
                    self._send_json({"error": "Booking not found"}, 404)
                    return
                conn.execute("UPDATE bookings SET status = 'Checked-Out' WHERE id = ?", (booking_id,))
                conn.execute("UPDATE rooms SET status = 'Available' WHERE id = ?", (booking["room_id"],))
                conn.commit()
                self._send_json({"message": "Checked out successfully"})

            elif path.startswith("/api/billing/") and path.endswith("/pay"):
                invoice_id = int(path.split("/")[-2])
                now = datetime.utcnow().isoformat(timespec="seconds")
                conn.execute("UPDATE invoices SET payment_status = 'Paid', paid_at = ? WHERE id = ?", (now, invoice_id))
                conn.commit()
                self._send_json({"message": "Invoice marked as Paid"})

            else:
                self._send_json({"error": "Endpoint not found"}, 404)
        finally:
            conn.close()


def run_server(host: str = "127.0.0.1", port: int = 8000) -> None:
    init_db()
    server = ThreadingHTTPServer((host, port), HotelAPIHandler)
    print(f"Hotel Management System running at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    run_server()
