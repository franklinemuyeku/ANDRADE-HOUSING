# Andrade Housing System

A multi-role property management and rental allocation web application built with **Flask**, **SQLAlchemy (SQLite)**, **Jinja2**, **Leaflet.js**, and vanilla CSS/JavaScript.

## Features

- **Public Property Marketplace**: Browse vacant units, filter by price, availability, and hierarchical location (`Country → County → Sub-County → Area`), and inspect unit details on an interactive dark-theme Leaflet map.
- **Tenant Portal**:
  - Lease available units via simulated M-Pesa **Buy Goods (Till)** STK Push or **Paybill** verification.
  - View printable/PDF rent payment receipts.
  - Track active lease details, payment history, and submit maintenance tickets.
- **Landlord Portal**:
  - Portfolio diagnostics (occupancy rate, monthly revenue, overdue accounts, payment ledger).
  - Add, edit, toggle occupancy, or remove vacant properties with up to 5 photos and interactive map pin placement.
  - Create and monitor caretaker accounts, review maintenance queues, and submit admin support tickets.
- **Caretaker Portal**:
  - Toggle unit occupancy (`vacant` / `occupied`), monitor overdue rent accounts, view payment receipts, and update maintenance ticket statuses (`pending` → `in progress` → `resolved`).
- **Admin Portal**:
  - System-wide analytics, user account management, property compliance overview, and landlord support ticket resolution.

## Project Structure

```text
ANDRADE HOUSING/
├── app.py                  # Flask application, routes, and database initialization
├── models.py               # SQLAlchemy models (User, House, MaintenanceIssue, SupportTicket, Payment)
├── requirements.txt        # Python dependencies
├── Start Andrade Housing.bat  # Windows one-click launcher
├── .env.example            # Sample environment configuration
├── static/
│   ├── css/                # Stylesheets (style.css, dashboard.css)
│   ├── js/                 # Frontend interactions (main.js)
│   ├── uploads/            # Uploaded property photos (ignored by git)
│   └── logo.png            # Application logo
├── templates/              # Jinja2 templates grouped by role (admin, auth, caretaker, landlord, tenant)
└── tests/                  # Automated unit & integration tests
```

## Quick Start (Local Development)

### 1. Clone the repository
```bash
git clone https://github.com/<your-username>/andrade-housing.git
cd andrade-housing
```

### 2. Create a virtual environment & install dependencies
```bash
python -m venv .venv
# On Windows (PowerShell or CMD):
.venv\Scripts\activate
# On macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure environment variables (optional)
```bash
copy .env.example .env   # Windows
# cp .env.example .env   # macOS/Linux
```
Update `SECRET_KEY` in `.env` before deploying.

### 4. Run the application
```bash
npm run dev
```
*(Or `npm.cmd run dev` in PowerShell, `python app.py`, or double-click `Start Andrade Housing.bat` on Windows.)*

Open your browser at `http://127.0.0.1:5000/`.

## Default Demo Accounts (Fresh Database)

When `database.db` does not exist yet, `app.py` automatically creates the tables and seeds initial demo accounts for testing:

| Role      | Username       | Email                  | Password      |
|-----------|----------------|------------------------|---------------|
| Admin     | `admin`        | `admin@andrade.com`    | `admin123`    |
| Landlord  | `BonnyLandlord`| `bonny@landlord.com`   | `landlord123` |
| Caretaker | `CaretakerSam` | `sam@caretaker.com`    | `caretaker123`|
| Tenant    | `TenantGrace`  | `grace@tenant.com`     | `tenant123`   |

> **Note:** Change default credentials and `SECRET_KEY` before using this application in a production environment.

## Running Tests

```bash
npm test
```
Or directly with Python:
```bash
python -m unittest discover -s tests -v
```
