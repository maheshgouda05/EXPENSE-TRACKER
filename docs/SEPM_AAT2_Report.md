# SEPM AAT-2 Academic Documentation: Expense Tracker Application

---

## 1. Problem Statement

Managing day-to-day personal finances using manual notes or scattered spreadsheets often leads to missed entries, poor visibility into monthly spending patterns, and difficulty adhering to monthly budgets. Students and individuals need a lightweight, reliable, and easy-to-use system to record daily income and expenses, categorize transactions accurately, track monthly budget thresholds before overspending occurs, and review visual summaries of their financial habits.

---

## 2. Objectives

1. To design and develop a full-stack web application using **HTML5, CSS3, JavaScript, Python (Flask), and SQLite** for personal income and expense management.
2. To provide full **CRUD (Create, Read, Update, Delete)** functionality for transactions with strict input validation on both frontend and backend.
3. To support structured **categorization** with pre-seeded default expense/income categories and custom category creation.
4. To implement **monthly budget tracking** (overall and category-wise) that dynamically computes spending, remaining balance, usage percentage, **80% warning alerts**, and **over-budget alerts**.
5. To generate **interactive analytical charts** (Monthly Income vs. Expenses Bar Chart, Expense Category Pie/Doughnut Chart, and 12-Month Trend Line Chart) using **Chart.js** and provide **CSV export** for offline record keeping.

---

## 3. Use Case Diagram

The primary actor is the **User**, who interacts with seven core use cases supported by the Flask backend and SQLite database.

```mermaid
flowchart LR
    User(["User"])

    UC1["View Financial Dashboard"]
    UC2["Add / Edit / Delete Transactions"]
    UC3["Search, Filter & Sort Transactions"]
    UC4["Manage Categories"]
    UC5["Set & Monitor Monthly Budgets"]
    UC6["View Analytics & Reports"]
    UC7["Export Transactions to CSV"]

    User --> UC1
    User --> UC2
    User --> UC3
    User --> UC4
    User --> UC5
    User --> UC6
    User --> UC7
```

---

## 4. Activity Diagram

The activity flow below depicts recording a transaction and triggering budget recalculations:

```mermaid
flowchart TD
    Start(["Start"]) --> OpenForm["Open Add Transaction / Quick Add Form"]
    OpenForm --> EnterDetails["Select Type (Income/Expense), Title, Amount, Category, Date, Notes"]
    EnterDetails --> ValidateClient{"Client-side Validation Passed?"}
    ValidateClient -- No --> ShowClientErr["Display Validation Error"] --> EnterDetails
    ValidateClient -- Yes --> SendAPI["POST /api/transactions"]
    SendAPI --> ValidateServer{"Server-side Validation & Category Type Match?"}
    ValidateServer -- No --> Return400["Return HTTP 400 Error"] --> ShowServerErr["Display Error Message"] --> EnterDetails
    ValidateServer -- Yes --> InsertDB["Insert Row into SQLite transactions Table"]
    InsertDB --> UpdateViews["Refresh Dashboard KPIs, Charts & Budget Calculations"]
    UpdateViews --> CheckBudget{"Monthly Spending >= 80% of Budget?"}
    CheckBudget -- "80% to <100%" --> WarnBanner["Show 80% Warning Banner on Budgets Page"]
    CheckBudget -- ">= 100%" --> AlertBanner["Show Budget Exceeded Alert Banner"]
    CheckBudget -- "< 80%" --> End(["Done"])
    WarnBanner --> End
    AlertBanner --> End
```

---

## 5. Database Design / ER Diagram

The SQLite database (`expense_tracker.db`) enforces referential integrity (`PRAGMA foreign_keys = ON;`) across three normalized tables:

1. **`categories`** — Stores default and custom income/expense categories.
2. **`transactions`** — Stores individual financial entries linked to `categories(id)` with `ON DELETE RESTRICT`.
3. **`budgets`** — Stores monthly overall (`category_id IS NULL`) and category-wise (`category_id` FK with `ON DELETE CASCADE`) spending limits.

```mermaid
erDiagram
    CATEGORIES ||--o{ TRANSACTIONS : "categorizes"
    CATEGORIES ||--o{ BUDGETS : "limits (optional)"

    CATEGORIES {
        INTEGER id PK
        TEXT name
        TEXT type "income | expense"
        TEXT color
        INTEGER is_default
        TEXT created_at
    }

    TRANSACTIONS {
        INTEGER id PK
        TEXT title
        REAL amount "CHECK > 0"
        TEXT type "income | expense"
        INTEGER category_id FK
        TEXT date "YYYY-MM-DD"
        TEXT description
        TEXT created_at
        TEXT updated_at
    }

    BUDGETS {
        INTEGER id PK
        INTEGER category_id FK "NULL = overall budget"
        INTEGER month "1..12"
        INTEGER year "2000..2100"
        REAL amount "CHECK > 0"
        TEXT created_at
        TEXT updated_at
    }
```

---

## 6. Implementation

The application follows a modular three-tier architecture:

- **Presentation Layer (`templates/`, `static/`):**
  - Clean light-themed responsive UI (`style.css`) with a fixed desktop sidebar and collapsible mobile drawer (`base.html`, `app.js`).
  - Seven dedicated pages: Dashboard (`index.html`), Transactions (`transactions.html`), Add Transaction (`add_transaction.html`), Categories (`categories.html`), Budgets (`budgets.html`), Reports (`reports.html`), and About Project (`about.html`).
  - Client-side data fetching and interactive Chart.js visualizations (`dashboard.js`, `reports.js`).
- **Application Layer (`app.py`):**
  - Flask application factory `create_app()` initializes the SQLite schema on startup and exposes HTML routes plus RESTful JSON/CSV endpoints.
  - Strict server-side validation checks for non-empty titles, positive finite amounts, valid `YYYY-MM-DD` dates, and matching category types.
- **Data Access Layer (`database.py`):**
  - All database queries use parameterized SQL placeholders (`?`) to prevent SQL injection.
  - Automatically seeds 8 default expense categories (`Food`, `Transportation`, `Shopping`, `Education`, `Entertainment`, `Healthcare`, `Bills and Utilities`, `Other`) and 5 default income categories (`Salary`, `Freelancing`, `Scholarship`, `Business`, `Other`).
  - Aggregates totals, monthly comparisons, budget progress (`spent`, `remaining`, `percentage`, `status`), and 12-month spending trends directly from SQLite records.

---

## 7. Conclusion

The Expense Tracker Application successfully fulfills all functional and non-functional objectives of the SEPM AAT-2 project. By combining a straightforward Flask backend, normalized SQLite persistence, responsive light-themed UI, real-time budget threshold monitoring, and interactive Chart.js reporting, the system delivers an intuitive, maintainable, and practical solution for everyday financial tracking.

---

## 8. References

1. Flask Documentation — Pallets Projects: https://flask.palletsprojects.com/
2. SQLite Documentation — SQLite Consortium: https://www.sqlite.org/docs.html
3. Python `sqlite3` Standard Library Documentation: https://docs.python.org/3/library/sqlite3.html
4. Chart.js Documentation: https://www.chartjs.org/docs/latest/
5. MDN Web Docs (HTML5, CSS3, Fetch API): https://developer.mozilla.org/
6. pytest Documentation: https://docs.pytest.org/
