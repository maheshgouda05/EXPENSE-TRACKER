"""
database.py - SQLite Database Layer for Expense Tracker Application

Handles database connection, schema creation, default category seeding,
and all parameterized CRUD/analytics queries for transactions, categories,
and budgets.
"""

import os
import sqlite3
from datetime import datetime

# Default SQLite database path in the project root
DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "expense_tracker.db")

# Default categories seeded automatically on first run
DEFAULT_EXPENSE_CATEGORIES = [
    ("Food", "#EA580C"),
    ("Transportation", "#2563EB"),
    ("Shopping", "#9333EA"),
    ("Education", "#0D9488"),
    ("Entertainment", "#DB2777"),
    ("Healthcare", "#DC2626"),
    ("Bills and Utilities", "#D97706"),
    ("Other", "#64748B"),
]

DEFAULT_INCOME_CATEGORIES = [
    ("Salary", "#16A34A"),
    ("Freelancing", "#0284C7"),
    ("Scholarship", "#7C3AED"),
    ("Business", "#059669"),
    ("Other", "#64748B"),
]


def get_connection(db_path=DEFAULT_DB_PATH):
    """Create and return a SQLite connection with Row factory and foreign keys enabled."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path=DEFAULT_DB_PATH):
    """
    Initialize the SQLite database schema and seed default categories
    if they do not already exist.
    """
    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()

        # 1. Categories table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                type TEXT NOT NULL CHECK(type IN ('income', 'expense')),
                color TEXT NOT NULL DEFAULT '#64748B',
                is_default INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(name, type)
            );
            """
        )

        # 2. Transactions table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                amount REAL NOT NULL CHECK(amount > 0),
                type TEXT NOT NULL CHECK(type IN ('income', 'expense')),
                category_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT
            );
            """
        )

        # Helpful indexes for sorting and filtering transactions
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(date);"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_transactions_type ON transactions(type);"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_transactions_category ON transactions(category_id);"
        )

        # 3. Budgets table (category_id IS NULL represents the overall monthly budget)
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS budgets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category_id INTEGER NULL,
                month INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
                year INTEGER NOT NULL CHECK(year >= 2000 AND year <= 2100),
                amount REAL NOT NULL CHECK(amount > 0),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE
            );
            """
        )

        # Enforce uniqueness for both overall monthly budgets and category-wise budgets
        cursor.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_overall_budget_month_year
            ON budgets(month, year)
            WHERE category_id IS NULL;
            """
        )
        cursor.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_category_budget_month_year
            ON budgets(category_id, month, year)
            WHERE category_id IS NOT NULL;
            """
        )

        # Seed default expense categories
        for name, color in DEFAULT_EXPENSE_CATEGORIES:
            cursor.execute(
                """
                INSERT OR IGNORE INTO categories (name, type, color, is_default)
                VALUES (?, 'expense', ?, 1);
                """,
                (name, color),
            )

        # Seed default income categories
        for name, color in DEFAULT_INCOME_CATEGORIES:
            cursor.execute(
                """
                INSERT OR IGNORE INTO categories (name, type, color, is_default)
                VALUES (?, 'income', ?, 1);
                """,
                (name, color),
            )

        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Category Operations
# ---------------------------------------------------------------------------

def get_categories(db_path=DEFAULT_DB_PATH, cat_type=None, include_stats=False):
    """Retrieve categories, optionally filtered by type and enriched with transaction totals."""
    conn = get_connection(db_path)
    try:
        if include_stats:
            query = """
                SELECT
                    c.id,
                    c.name,
                    c.type,
                    c.color,
                    c.is_default,
                    c.created_at,
                    COUNT(t.id) AS transaction_count,
                    COALESCE(SUM(t.amount), 0.0) AS total_amount
                FROM categories c
                LEFT JOIN transactions t ON t.category_id = c.id
            """
            params = []
            if cat_type in ("income", "expense"):
                query += " WHERE c.type = ?"
                params.append(cat_type)
            query += " GROUP BY c.id ORDER BY c.type ASC, c.is_default DESC, c.name ASC"
        else:
            query = "SELECT id, name, type, color, is_default, created_at FROM categories"
            params = []
            if cat_type in ("income", "expense"):
                query += " WHERE type = ?"
                params.append(cat_type)
            query += " ORDER BY type ASC, is_default DESC, name ASC"

        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_category_by_id(db_path, category_id):
    """Fetch a single category by ID."""
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT id, name, type, color, is_default, created_at FROM categories WHERE id = ?",
            (category_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def create_category(db_path, name, cat_type, color="#0F766E"):
    """Insert a new custom category and return the created record."""
    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO categories (name, type, color, is_default)
            VALUES (?, ?, ?, 0);
            """,
            (name.strip(), cat_type, color),
        )
        conn.commit()
        new_id = cursor.lastrowid
        row = conn.execute(
            "SELECT id, name, type, color, is_default, created_at FROM categories WHERE id = ?",
            (new_id,),
        ).fetchone()
        return dict(row)
    finally:
        conn.close()


def delete_category(db_path, category_id):
    """
    Delete a custom category if it is not a default category and has no transactions.
    Returns (success: bool, message: str).
    """
    conn = get_connection(db_path)
    try:
        category = conn.execute(
            "SELECT id, name, is_default FROM categories WHERE id = ?",
            (category_id,),
        ).fetchone()
        if not category:
            return False, "Category not found."
        if category["is_default"] == 1:
            return False, "Default categories cannot be deleted."

        tx_count = conn.execute(
            "SELECT COUNT(*) AS cnt FROM transactions WHERE category_id = ?",
            (category_id,),
        ).fetchone()["cnt"]
        if tx_count > 0:
            return False, (
                f"Cannot delete '{category['name']}' because {tx_count} "
                "transaction(s) use this category."
            )

        conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))
        conn.commit()
        return True, "Category deleted successfully."
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Transaction Operations
# ---------------------------------------------------------------------------

def create_transaction(db_path, title, amount, tx_type, category_id, date, description=""):
    """Insert a new transaction and return the newly created record with category info."""
    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO transactions (title, amount, type, category_id, date, description)
            VALUES (?, ?, ?, ?, ?, ?);
            """,
            (title.strip(), float(amount), tx_type, int(category_id), date, description.strip()),
        )
        conn.commit()
        return _fetch_transaction_by_id_conn(conn, cursor.lastrowid)
    finally:
        conn.close()


def _fetch_transaction_by_id_conn(conn, tx_id):
    """Helper to fetch a single joined transaction using an open connection."""
    row = conn.execute(
        """
        SELECT
            t.id,
            t.title,
            t.amount,
            t.type,
            t.category_id,
            c.name AS category_name,
            c.color AS category_color,
            t.date,
            t.description,
            t.created_at,
            t.updated_at
        FROM transactions t
        JOIN categories c ON t.category_id = c.id
        WHERE t.id = ?;
        """,
        (tx_id,),
    ).fetchone()
    return dict(row) if row else None


def get_transaction_by_id(db_path, tx_id):
    """Fetch a single transaction with its category details."""
    conn = get_connection(db_path)
    try:
        return _fetch_transaction_by_id_conn(conn, tx_id)
    finally:
        conn.close()


def get_transactions(
    db_path=DEFAULT_DB_PATH,
    search=None,
    tx_type=None,
    category_id=None,
    start_date=None,
    end_date=None,
    month=None,
    year=None,
    sort_by="date",
    sort_order="desc",
    limit=None,
):
    """
    Query transactions with flexible search, filtering, sorting, and optional limit.
    All filter values are passed via parameterized placeholders.
    """
    conn = get_connection(db_path)
    try:
        query = """
            SELECT
                t.id,
                t.title,
                t.amount,
                t.type,
                t.category_id,
                c.name AS category_name,
                c.color AS category_color,
                t.date,
                t.description,
                t.created_at,
                t.updated_at
            FROM transactions t
            JOIN categories c ON t.category_id = c.id
            WHERE 1 = 1
        """
        params = []

        if search:
            like_term = f"%{search.strip()}%"
            query += " AND (t.title LIKE ? OR t.description LIKE ? OR c.name LIKE ?)"
            params.extend([like_term, like_term, like_term])

        if tx_type in ("income", "expense"):
            query += " AND t.type = ?"
            params.append(tx_type)

        if category_id is not None and str(category_id).strip() != "":
            query += " AND t.category_id = ?"
            params.append(int(category_id))

        if start_date:
            query += " AND t.date >= ?"
            params.append(start_date)

        if end_date:
            query += " AND t.date <= ?"
            params.append(end_date)

        if year is not None and str(year).strip() != "":
            query += " AND substr(t.date, 1, 4) = ?"
            params.append(f"{int(year):04d}")

        if month is not None and str(month).strip() != "":
            query += " AND substr(t.date, 6, 2) = ?"
            params.append(f"{int(month):02d}")

        # Whitelist sort column & direction to prevent SQL injection
        sort_column_map = {
            "date": "t.date",
            "amount": "t.amount",
            "title": "t.title",
            "created_at": "t.id",
        }
        order_col = sort_column_map.get(sort_by, "t.date")
        order_dir = "ASC" if str(sort_order).lower() == "asc" else "DESC"

        query += f" ORDER BY {order_col} {order_dir}, t.id DESC"

        if limit is not None:
            query += " LIMIT ?"
            params.append(int(limit))

        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def update_transaction(db_path, tx_id, title, amount, tx_type, category_id, date, description=""):
    """Update an existing transaction and return the updated record, or None if missing."""
    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE transactions
            SET title = ?,
                amount = ?,
                type = ?,
                category_id = ?,
                date = ?,
                description = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?;
            """,
            (
                title.strip(),
                float(amount),
                tx_type,
                int(category_id),
                date,
                description.strip(),
                int(tx_id),
            ),
        )
        conn.commit()
        if cursor.rowcount == 0:
            return None
        return _fetch_transaction_by_id_conn(conn, int(tx_id))
    finally:
        conn.close()


def delete_transaction(db_path, tx_id):
    """Delete a transaction by ID. Returns True if deleted, False if not found."""
    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM transactions WHERE id = ?;", (int(tx_id),))
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Budget Operations & Calculations
# ---------------------------------------------------------------------------

def _compute_budget_status(limit_amount, spent_amount):
    """Calculate remaining amount, percentage used, and alert status."""
    remaining = round(limit_amount - spent_amount, 2)
    percentage = round((spent_amount / limit_amount) * 100, 1) if limit_amount > 0 else 0.0
    if percentage >= 100.0:
        status = "exceeded"
    elif percentage >= 80.0:
        status = "warning"
    else:
        status = "normal"
    return remaining, percentage, status


def upsert_budget(db_path, month, year, amount, category_id=None):
    """
    Create or update an overall monthly budget (category_id is None)
    or a category-wise monthly budget (category_id is set).
    """
    conn = get_connection(db_path)
    try:
        month = int(month)
        year = int(year)
        amount = float(amount)
        cursor = conn.cursor()

        if category_id is None:
            existing = conn.execute(
                "SELECT id FROM budgets WHERE category_id IS NULL AND month = ? AND year = ?;",
                (month, year),
            ).fetchone()
            if existing:
                cursor.execute(
                    """
                    UPDATE budgets
                    SET amount = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?;
                    """,
                    (amount, existing["id"]),
                )
                budget_id = existing["id"]
            else:
                cursor.execute(
                    """
                    INSERT INTO budgets (category_id, month, year, amount)
                    VALUES (NULL, ?, ?, ?);
                    """,
                    (month, year, amount),
                )
                budget_id = cursor.lastrowid
        else:
            category_id = int(category_id)
            existing = conn.execute(
                "SELECT id FROM budgets WHERE category_id = ? AND month = ? AND year = ?;",
                (category_id, month, year),
            ).fetchone()
            if existing:
                cursor.execute(
                    """
                    UPDATE budgets
                    SET amount = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?;
                    """,
                    (amount, existing["id"]),
                )
                budget_id = existing["id"]
            else:
                cursor.execute(
                    """
                    INSERT INTO budgets (category_id, month, year, amount)
                    VALUES (?, ?, ?, ?);
                    """,
                    (category_id, month, year, amount),
                )
                budget_id = cursor.lastrowid

        conn.commit()
        row = conn.execute(
            """
            SELECT b.id, b.category_id, c.name AS category_name, c.color AS category_color,
                   b.month, b.year, b.amount
            FROM budgets b
            LEFT JOIN categories c ON b.category_id = c.id
            WHERE b.id = ?;
            """,
            (budget_id,),
        ).fetchone()
        return dict(row)
    finally:
        conn.close()


def get_budgets_with_spending(db_path, month, year):
    """
    Return the overall monthly budget and all category-wise budgets for a given
    month and year, enriched with actual spending calculated from transactions.
    """
    conn = get_connection(db_path)
    try:
        month = int(month)
        year = int(year)
        month_str = f"{month:02d}"
        year_str = f"{year:04d}"

        # Total expense spent in the given month/year
        total_spent_row = conn.execute(
            """
            SELECT COALESCE(SUM(amount), 0.0) AS spent
            FROM transactions
            WHERE type = 'expense'
              AND substr(date, 1, 4) = ?
              AND substr(date, 6, 2) = ?;
            """,
            (year_str, month_str),
        ).fetchone()
        total_month_spent = round(float(total_spent_row["spent"]), 2)

        # Spending per category in the given month/year
        cat_spent_rows = conn.execute(
            """
            SELECT category_id, COALESCE(SUM(amount), 0.0) AS spent
            FROM transactions
            WHERE type = 'expense'
              AND substr(date, 1, 4) = ?
              AND substr(date, 6, 2) = ?
            GROUP BY category_id;
            """,
            (year_str, month_str),
        ).fetchall()
        spent_by_cat = {row["category_id"]: round(float(row["spent"]), 2) for row in cat_spent_rows}

        # Overall budget record
        overall_row = conn.execute(
            """
            SELECT id, category_id, month, year, amount
            FROM budgets
            WHERE category_id IS NULL AND month = ? AND year = ?;
            """,
            (month, year),
        ).fetchone()

        overall_budget = None
        if overall_row:
            limit_amt = round(float(overall_row["amount"]), 2)
            remaining, percentage, status = _compute_budget_status(limit_amt, total_month_spent)
            overall_budget = {
                "id": overall_row["id"],
                "category_id": None,
                "category_name": "Overall Monthly Budget",
                "month": month,
                "year": year,
                "budget_amount": limit_amt,
                "spent_amount": total_month_spent,
                "remaining_amount": remaining,
                "percentage": percentage,
                "status": status,
            }

        # Category-wise budget records
        cat_budget_rows = conn.execute(
            """
            SELECT b.id, b.category_id, c.name AS category_name, c.color AS category_color,
                   b.month, b.year, b.amount
            FROM budgets b
            JOIN categories c ON b.category_id = c.id
            WHERE b.category_id IS NOT NULL AND b.month = ? AND b.year = ?
            ORDER BY c.name ASC;
            """,
            (month, year),
        ).fetchall()

        category_budgets = []
        for row in cat_budget_rows:
            limit_amt = round(float(row["amount"]), 2)
            spent_amt = spent_by_cat.get(row["category_id"], 0.0)
            remaining, percentage, status = _compute_budget_status(limit_amt, spent_amt)
            category_budgets.append(
                {
                    "id": row["id"],
                    "category_id": row["category_id"],
                    "category_name": row["category_name"],
                    "category_color": row["category_color"],
                    "month": month,
                    "year": year,
                    "budget_amount": limit_amt,
                    "spent_amount": spent_amt,
                    "remaining_amount": remaining,
                    "percentage": percentage,
                    "status": status,
                }
            )

        return {
            "month": month,
            "year": year,
            "total_month_spent": total_month_spent,
            "overall_budget": overall_budget,
            "category_budgets": category_budgets,
        }
    finally:
        conn.close()


def delete_budget(db_path, budget_id):
    """Delete a budget entry by ID."""
    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM budgets WHERE id = ?;", (int(budget_id),))
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Dashboard & Reports Queries
# ---------------------------------------------------------------------------

def get_dashboard_summary(db_path=DEFAULT_DB_PATH, month=None, year=None):
    """
    Calculate all dashboard KPIs and chart datasets directly from SQLite:
    - Total Balance, Total Income, Total Expenses
    - Current Month Expenses & Income
    - Recent Transactions (latest 6)
    - Expense Breakdown by Category (all-time or current month if available, plus both)
    - Monthly Income vs Expenses Series (last 6 months ending at target month/year)
    """
    now = datetime.now()
    target_month = int(month) if month else now.month
    target_year = int(year) if year else now.year
    month_str = f"{target_month:02d}"
    year_str = f"{target_year:04d}"

    conn = get_connection(db_path)
    try:
        # All-time totals
        totals = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN type = 'income' THEN amount ELSE 0 END), 0.0) AS total_income,
                COALESCE(SUM(CASE WHEN type = 'expense' THEN amount ELSE 0 END), 0.0) AS total_expenses,
                COUNT(*) AS total_transactions
            FROM transactions;
            """
        ).fetchone()

        total_income = round(float(totals["total_income"]), 2)
        total_expenses = round(float(totals["total_expenses"]), 2)
        total_balance = round(total_income - total_expenses, 2)

        # Current month totals
        month_totals = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN type = 'income' THEN amount ELSE 0 END), 0.0) AS month_income,
                COALESCE(SUM(CASE WHEN type = 'expense' THEN amount ELSE 0 END), 0.0) AS month_expenses
            FROM transactions
            WHERE substr(date, 1, 4) = ? AND substr(date, 6, 2) = ?;
            """,
            (year_str, month_str),
        ).fetchone()

        current_month_income = round(float(month_totals["month_income"]), 2)
        current_month_expenses = round(float(month_totals["month_expenses"]), 2)

        # Recent transactions (top 6 by date desc, id desc)
        recent_rows = conn.execute(
            """
            SELECT
                t.id, t.title, t.amount, t.type, t.category_id,
                c.name AS category_name, c.color AS category_color,
                t.date, t.description
            FROM transactions t
            JOIN categories c ON t.category_id = c.id
            ORDER BY t.date DESC, t.id DESC
            LIMIT 6;
            """
        ).fetchall()
        recent_transactions = [dict(r) for r in recent_rows]

        # Expense breakdown by category (all expenses)
        cat_rows = conn.execute(
            """
            SELECT
                c.id AS category_id,
                c.name AS category_name,
                c.color AS category_color,
                COALESCE(SUM(t.amount), 0.0) AS total_amount,
                COUNT(t.id) AS tx_count
            FROM transactions t
            JOIN categories c ON t.category_id = c.id
            WHERE t.type = 'expense'
            GROUP BY c.id
            ORDER BY total_amount DESC;
            """
        ).fetchall()
        expense_by_category = [dict(r) for r in cat_rows]

        # Monthly Income vs Expenses for the last 6 months ending in target_year/target_month
        months_window = []
        y, m = target_year, target_month
        for _ in range(6):
            months_window.append((y, m))
            m -= 1
            if m == 0:
                m = 12
                y -= 1
        months_window.reverse()

        monthly_series = []
        for yr, mo in months_window:
            ym_row = conn.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN type = 'income' THEN amount ELSE 0 END), 0.0) AS income,
                    COALESCE(SUM(CASE WHEN type = 'expense' THEN amount ELSE 0 END), 0.0) AS expense
                FROM transactions
                WHERE substr(date, 1, 4) = ? AND substr(date, 6, 2) = ?;
                """,
                (f"{yr:04d}", f"{mo:02d}"),
            ).fetchone()
            label = datetime(yr, mo, 1).strftime("%b %Y")
            monthly_series.append(
                {
                    "year": yr,
                    "month": mo,
                    "label": label,
                    "income": round(float(ym_row["income"]), 2),
                    "expense": round(float(ym_row["expense"]), 2),
                }
            )

        return {
            "total_balance": total_balance,
            "total_income": total_income,
            "total_expenses": total_expenses,
            "total_transactions": totals["total_transactions"],
            "current_month": target_month,
            "current_year": target_year,
            "current_month_label": datetime(target_year, target_month, 1).strftime("%B %Y"),
            "current_month_income": current_month_income,
            "current_month_expenses": current_month_expenses,
            "recent_transactions": recent_transactions,
            "expense_by_category": expense_by_category,
            "monthly_series": monthly_series,
        }
    finally:
        conn.close()


def get_reports_data(db_path=DEFAULT_DB_PATH, month=None, year=None):
    """
    Generate detailed analytics and report data filtered by year and optional month:
    - Income & Expense totals and net savings
    - Category-wise expense breakdown with percentage shares
    - Category-wise income breakdown with percentage shares
    - Monthly trend across all 12 months of the selected year
    - Filtered transaction count
    """
    now = datetime.now()
    target_year = int(year) if year else now.year
    target_month = int(month) if (month is not None and str(month).strip() != "") else None
    year_str = f"{target_year:04d}"

    conn = get_connection(db_path)
    try:
        where_clause = "WHERE substr(t.date, 1, 4) = ?"
        params = [year_str]
        if target_month is not None:
            where_clause += " AND substr(t.date, 6, 2) = ?"
            params.append(f"{target_month:02d}")

        summary_row = conn.execute(
            f"""
            SELECT
                COALESCE(SUM(CASE WHEN t.type = 'income' THEN t.amount ELSE 0 END), 0.0) AS total_income,
                COALESCE(SUM(CASE WHEN t.type = 'expense' THEN t.amount ELSE 0 END), 0.0) AS total_expense,
                COUNT(CASE WHEN t.type = 'income' THEN 1 END) AS income_count,
                COUNT(CASE WHEN t.type = 'expense' THEN 1 END) AS expense_count
            FROM transactions t
            {where_clause};
            """,
            params,
        ).fetchone()

        total_income = round(float(summary_row["total_income"]), 2)
        total_expense = round(float(summary_row["total_expense"]), 2)
        net_savings = round(total_income - total_expense, 2)
        savings_rate = round((net_savings / total_income) * 100, 1) if total_income > 0 else 0.0

        # Expense breakdown by category
        exp_cat_rows = conn.execute(
            f"""
            SELECT
                c.id AS category_id,
                c.name AS category_name,
                c.color AS category_color,
                COALESCE(SUM(t.amount), 0.0) AS total_amount,
                COUNT(t.id) AS tx_count
            FROM transactions t
            JOIN categories c ON t.category_id = c.id
            {where_clause} AND t.type = 'expense'
            GROUP BY c.id
            ORDER BY total_amount DESC;
            """,
            params,
        ).fetchall()

        expense_categories = []
        for row in exp_cat_rows:
            amt = round(float(row["total_amount"]), 2)
            share = round((amt / total_expense) * 100, 1) if total_expense > 0 else 0.0
            expense_categories.append(
                {
                    "category_id": row["category_id"],
                    "category_name": row["category_name"],
                    "category_color": row["category_color"],
                    "total_amount": amt,
                    "tx_count": row["tx_count"],
                    "percentage": share,
                }
            )

        # Income breakdown by category
        inc_cat_rows = conn.execute(
            f"""
            SELECT
                c.id AS category_id,
                c.name AS category_name,
                c.color AS category_color,
                COALESCE(SUM(t.amount), 0.0) AS total_amount,
                COUNT(t.id) AS tx_count
            FROM transactions t
            JOIN categories c ON t.category_id = c.id
            {where_clause} AND t.type = 'income'
            GROUP BY c.id
            ORDER BY total_amount DESC;
            """,
            params,
        ).fetchall()

        income_categories = []
        for row in inc_cat_rows:
            amt = round(float(row["total_amount"]), 2)
            share = round((amt / total_income) * 100, 1) if total_income > 0 else 0.0
            income_categories.append(
                {
                    "category_id": row["category_id"],
                    "category_name": row["category_name"],
                    "category_color": row["category_color"],
                    "total_amount": amt,
                    "tx_count": row["tx_count"],
                    "percentage": share,
                }
            )

        # 12-month trend for target_year
        monthly_rows = conn.execute(
            """
            SELECT
                CAST(substr(date, 6, 2) AS INTEGER) AS month_num,
                COALESCE(SUM(CASE WHEN type = 'income' THEN amount ELSE 0 END), 0.0) AS income,
                COALESCE(SUM(CASE WHEN type = 'expense' THEN amount ELSE 0 END), 0.0) AS expense
            FROM transactions
            WHERE substr(date, 1, 4) = ?
            GROUP BY month_num;
            """,
            (year_str,),
        ).fetchall()
        month_map = {r["month_num"]: r for r in monthly_rows}

        monthly_trends = []
        for m_num in range(1, 13):
            row = month_map.get(m_num)
            inc = round(float(row["income"]), 2) if row else 0.0
            exp = round(float(row["expense"]), 2) if row else 0.0
            monthly_trends.append(
                {
                    "month": m_num,
                    "label": datetime(target_year, m_num, 1).strftime("%b"),
                    "income": inc,
                    "expense": exp,
                    "net": round(inc - exp, 2),
                }
            )

        # Available years from transactions (plus current year)
        year_rows = conn.execute(
            "SELECT DISTINCT CAST(substr(date, 1, 4) AS INTEGER) AS yr FROM transactions ORDER BY yr DESC;"
        ).fetchall()
        available_years = sorted(
            {now.year, target_year} | {r["yr"] for r in year_rows if r["yr"]},
            reverse=True,
        )

        return {
            "year": target_year,
            "month": target_month,
            "period_label": (
                datetime(target_year, target_month, 1).strftime("%B %Y")
                if target_month
                else f"Year {target_year}"
            ),
            "total_income": total_income,
            "total_expense": total_expense,
            "net_savings": net_savings,
            "savings_rate": savings_rate,
            "income_count": summary_row["income_count"],
            "expense_count": summary_row["expense_count"],
            "expense_categories": expense_categories,
            "income_categories": income_categories,
            "monthly_trends": monthly_trends,
            "available_years": available_years,
        }
    finally:
        conn.close()
