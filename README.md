hi, this is sepm aat2

# Expense Tracker Application (SEPM AAT-2)

A clean, full-stack personal **Expense Tracker Application** built for the **Software Engineering and Management (SEPM) AAT-2** academic project. It enables users to record daily income and expenses, organize transactions by category, track monthly budgets with threshold alerts, and inspect spending analytics with Chart.js and CSV export.

## Technology Stack

- **Frontend:** HTML5, CSS3, Vanilla JavaScript, Chart.js (`static/js/chart.umd.min.js`)
- **Backend:** Python 3, Flask
- **Database:** SQLite 3 (`expense_tracker.db`, created automatically on first run)
- **Testing:** pytest

## Project Structure

```text
sepm aat2 project/
├── app.py                     # Flask application factory, page routes, and REST APIs
├── database.py                # SQLite connection, schema init, seeding, and SQL queries
├── requirements.txt           # Python dependencies (Flask, pytest)
├── README.md                  # Setup and usage guide
├── expense_tracker.db         # SQLite database (auto-created on startup)
├── docs/
│   └── SEPM_AAT2_Report.md    # Academic documentation (Problem, Objectives, Diagrams, ER, etc.)
├── templates/
│   ├── base.html              # Shared responsive layout and navigation sidebar
│   ├── index.html             # Financial Dashboard
│   ├── transactions.html      # All Transactions (search, filter, sort, edit, delete)
│   ├── add_transaction.html   # Dedicated Add Transaction form
│   ├── categories.html        # Default and custom Category Management
│   ├── budgets.html           # Overall and category-wise Monthly Budgets
│   ├── reports.html           # Monthly/Annual Reports, Charts, and CSV export
│   └── about.html             # About Project page
├── static/
│   ├── css/
│   │   └── style.css          # Light-theme responsive dashboard styles
│   ├── js/
│   │   ├── app.js             # Shared helpers (API fetch, formatting, toasts, drawer)
│   │   ├── dashboard.js       # Dashboard KPIs, charts, recent transactions, quick add
│   │   ├── transactions.js    # Search, filter, sort, edit/delete modals
│   │   ├── add_transaction.js # Add transaction validation and submission
│   │   ├── categories.js      # Category listing, creation, and deletion
│   │   ├── budgets.js         # Budget limits, progress bars, 80%/100% alerts
│   │   ├── reports.js         # Pie/Bar/Trend charts and CSV export trigger
│   │   └── chart.umd.min.js   # Local Chart.js v4.4.4 bundle (works offline)
│   └── images/
└── tests/
    └── test_app.py            # Automated pytest suite
```

## Installation and Running Locally

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the Flask application:**
   ```bash
   python3 app.py
   ```
   The SQLite database (`expense_tracker.db`) and default categories are created automatically on first startup.

3. **Open in browser:**
   Visit [http://127.0.0.1:5000](http://127.0.0.1:5000)

## Running Tests

```bash
python3 -m pytest -v
```

## Implemented REST API Endpoints

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/dashboard` | Dashboard KPIs, recent transactions, category breakdown, 6-month series |
| `GET` | `/api/transactions` | List transactions with search, type/category/date filters, and sorting |
| `POST` | `/api/transactions` | Create a new income or expense transaction (validated) |
| `GET` | `/api/transactions/<id>` | Retrieve a single transaction |
| `PUT` | `/api/transactions/<id>` | Update an existing transaction |
| `DELETE` | `/api/transactions/<id>` | Delete a transaction |
| `GET` | `/api/categories` | List all categories (with optional `?type=` and `?include_stats=1`) |
| `POST` | `/api/categories` | Create a custom category |
| `DELETE` | `/api/categories/<id>` | Delete an unused custom category |
| `GET` | `/api/budgets` | Fetch overall & category-wise budgets with real-time spending |
| `POST` | `/api/budgets` | Create or update an overall or category monthly budget |
| `DELETE` | `/api/budgets/<id>` | Remove a budget entry |
| `GET` | `/api/reports` | Monthly/annual income & expense reports and 12-month trends |
| `GET` | `/api/export/csv` | Export filtered transactions as a downloadable CSV file |

hi, this is sepm aat2