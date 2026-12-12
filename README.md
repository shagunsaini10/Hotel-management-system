# GrandStay — Hotel Management System

A full-stack Hotel Management System with a Python + SQLite backend and a modern web interface for room booking, billing, customer management, and automated rent handling for individual and corporate clients.

## Features
- **Dashboard**: Live occupancy rate, active bookings, paid/pending revenue, and individual vs. corporate client mix.
- **Room Management**: Room inventory (`Single`, `Double`, `Deluxe`, `Suite`), floor, nightly rates, and status (`Available`, `Occupied`, `Maintenance`).
- **Client Management**: Separate workflows for **Individual** and **Corporate** clients (company name, Tax ID/GSTIN, and configurable corporate discount %).
- **Room Booking & Automated Rent**: Real-time rent preview and automatic invoice generation:
  - **Individual**: `Per-Stay` billing cycle + 12% GST/tax + optional extra charges.
  - **Corporate**: `Monthly-Corporate` billing cycle + automatic corporate discount + 12% GST/tax.
- **Billing & Invoices**: Itemized invoice ledger with one-click payment settlement and check-out room release.

## Project Structure
```text
hotel mangement system/
├── backend/
│   ├── db.py          # SQLite schema, seed data, and automated rent engine
│   └── server.py      # REST API & static file server (Python stdlib)
├── frontend/
│   ├── index.html     # Web interface
│   ├── styles.css     # Dark-mode dashboard styling
│   └── app.js         # Frontend state & API integration
└── README.md
```

## How to Run
```powershell
cd "c:\Users\asus\Desktop\hotel mangement system\backend"
python server.py
```
Then open `http://127.0.0.1:8000` in your browser.
