# GreenLeaf Grocers — Inventory & Sales Management System

A Flask + SQLite web application for grocery inventory, billing, stock alerts and sales analytics.

## Requirements
- Python 3.10 or newer
- VS Code (recommended)

## Setup (Windows)
1. Extract the ZIP file.
2. Open the `greenleaf_inventory` folder in VS Code.
3. Open Terminal and create a virtual environment:
   ```bash
   python -m venv venv
   ```
4. Activate it:
   ```bash
   venv\\Scripts\\activate
   ```
5. Install packages:
   ```bash
   pip install -r requirements.txt
   ```
6. Create database and sample products:
   ```bash
   python -c "from app import init_db; init_db()"
   ```
7. (Optional) Generate 50+ products and 550 sample sales:
   ```bash
   python seed_data.py
   ```
8. Run:
   ```bash
   python app.py
   ```
9. Open `http://127.0.0.1:5000` in your browser.

## Demo login
- Admin: `admin` / `admin123`
- Cashier: `cashier` / `cashier123`

Change the demo passwords and `SECRET_KEY` before deployment. The default secret key is for local learning only.

## Features
- Admin/cashier login with password hashing
- Product create, edit, delete, search and CSV import
- Multi-item billing, discount, automatic stock deduction and printable bill
- Low-stock and 15-day expiry alerts
- Date-range revenue, average bill value, top products, category revenue and slow-moving products
- CSV sales report export and daily revenue chart
- 10 pytest tests

## Run tests
```bash
pytest -q
```

## CSV import format
Required columns: `name,category,unit_price,stock_qty`
Optional columns: `reorder_level,expiry_date`

## Important project notes
- This is an educational starter project. Add CSRF protection, stricter input validation, audit logs, backups and production server configuration before real business use.
- SQLite is suitable for a small demonstration. For multi-user production use, consider PostgreSQL.
# Greenleafinventory
