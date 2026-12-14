"""
tests/test_app.py - Automated Test Suite for Expense Tracker (SEPM AAT-2)

Verifies database schema initialization, default categories, transaction CRUD,
validation, search/filter/sort, monthly and category calculations, budget
thresholds (80% warning, 100% exceeded), reports, CSV export, and persistence
across app restarts.
"""

import csv
import io
import os
import sys

import pytest

# Ensure project root is importable
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app import create_app


@pytest.fixture
def db_file(tmp_path):
    """Provide an isolated temporary SQLite database path per test."""
    return str(tmp_path / "test_expense_tracker.db")


@pytest.fixture
def client(db_file):
    """Provide a Flask test client backed by the temporary SQLite database."""
    app = create_app(db_path=db_file)
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


def _get_category_id(client, name, cat_type):
    res = client.get(f"/api/categories?type={cat_type}")
    assert res.status_code == 200
    for cat in res.get_json()["categories"]:
        if cat["name"] == name:
            return cat["id"]
    raise AssertionError(f"Category {name} ({cat_type}) not found")


def test_all_ui_pages_render(client):
    """All 7 UI pages must return HTTP 200 without template errors."""
    routes = [
        "/",
        "/transactions",
        "/add-transaction",
        "/categories",
        "/budgets",
        "/reports",
        "/about",
    ]
    for route in routes:
        res = client.get(route)
        assert res.status_code == 200, f"Route {route} failed with {res.status_code}"


def test_default_categories_seeded(client):
    """Default expense and income categories are automatically seeded on startup."""
    exp_res = client.get("/api/categories?type=expense")
    inc_res = client.get("/api/categories?type=income")
    exp_names = {c["name"] for c in exp_res.get_json()["categories"]}
    inc_names = {c["name"] for c in inc_res.get_json()["categories"]}

    assert {
        "Food",
        "Transportation",
        "Shopping",
        "Education",
        "Entertainment",
        "Healthcare",
        "Bills and Utilities",
        "Other",
    }.issubset(exp_names)

    assert {
        "Salary",
        "Freelancing",
        "Scholarship",
        "Business",
        "Other",
    }.issubset(inc_names)


def test_add_income_and_expense_and_validation(client):
    """Adding valid income/expense works; invalid inputs are rejected with 400."""
    salary_id = _get_category_id(client, "Salary", "income")
    food_id = _get_category_id(client, "Food", "expense")

    # Add income
    res_inc = client.post(
        "/api/transactions",
        json={
            "title": "Monthly Salary",
            "amount": 50000,
            "type": "income",
            "category_id": salary_id,
            "date": "2026-12-01",
            "description": "December payroll",
        },
    )
    assert res_inc.status_code == 201
    assert res_inc.get_json()["transaction"]["amount"] == 50000.0

    # Add expense
    res_exp = client.post(
        "/api/transactions",
        json={
            "title": "Lunch",
            "amount": 250.5,
            "type": "expense",
            "category_id": food_id,
            "date": "2026-12-05",
            "description": "Campus canteen",
        },
    )
    assert res_exp.status_code == 201

    # Validation checks: negative amount, zero amount, empty title, mismatched category
    bad_payloads = [
        {"title": "", "amount": 100, "type": "expense", "category_id": food_id, "date": "2026-12-05"},
        {"title": "Bad", "amount": -50, "type": "expense", "category_id": food_id, "date": "2026-12-05"},
        {"title": "Zero", "amount": 0, "type": "expense", "category_id": food_id, "date": "2026-12-05"},
        {"title": "Mismatch", "amount": 100, "type": "income", "category_id": food_id, "date": "2026-12-05"},
        {"title": "BadDate", "amount": 100, "type": "expense", "category_id": food_id, "date": "12-05-2026"},
    ]
    for payload in bad_payloads:
        bad_res = client.post("/api/transactions", json=payload)
        assert bad_res.status_code == 400


def test_edit_and_delete_transactions(client):
    """Editing updates SQLite fields; deleting removes the record."""
    food_id = _get_category_id(client, "Food", "expense")
    edu_id = _get_category_id(client, "Education", "expense")

    created = client.post(
        "/api/transactions",
        json={
            "title": "Textbooks",
            "amount": 800,
            "type": "expense",
            "category_id": food_id,
            "date": "2026-12-02",
        },
    ).get_json()["transaction"]

    # Edit title, amount, and category
    upd = client.put(
        f"/api/transactions/{created['id']}",
        json={
            "title": "SEPM Textbooks",
            "amount": 950,
            "type": "expense",
            "category_id": edu_id,
            "date": "2026-12-03",
            "description": "Updated category",
        },
    )
    assert upd.status_code == 200
    updated_tx = upd.get_json()["transaction"]
    assert updated_tx["title"] == "SEPM Textbooks"
    assert updated_tx["amount"] == 950.0
    assert updated_tx["category_name"] == "Education"

    # Delete transaction
    del_res = client.delete(f"/api/transactions/{created['id']}")
    assert del_res.status_code == 200

    get_res = client.get(f"/api/transactions/{created['id']}")
    assert get_res.status_code == 404


def test_search_filter_and_sort(client):
    """Verify search text, type/category/date filters, and date/amount sorting."""
    food_id = _get_category_id(client, "Food", "expense")
    travel_id = _get_category_id(client, "Transportation", "expense")
    freelance_id = _get_category_id(client, "Freelancing", "income")

    entries = [
        {"title": "Coffee", "amount": 120, "type": "expense", "category_id": food_id, "date": "2026-11-10"},
        {"title": "Metro Card", "amount": 500, "type": "expense", "category_id": travel_id, "date": "2026-12-01"},
        {"title": "Web Project", "amount": 12000, "type": "income", "category_id": freelance_id, "date": "2026-12-08"},
    ]
    for e in entries:
        assert client.post("/api/transactions", json=e).status_code == 201

    # Search
    res_search = client.get("/api/transactions?search=Metro").get_json()
    assert res_search["count"] == 1
    assert res_search["transactions"][0]["title"] == "Metro Card"

    # Filter by type + date range
    res_filter = client.get(
        "/api/transactions?type=expense&start_date=2026-12-01&end_date=2026-12-31"
    ).get_json()
    assert res_filter["count"] == 1
    assert res_filter["transactions"][0]["title"] == "Metro Card"

    # Sort by amount asc
    res_sort = client.get("/api/transactions?sort_by=amount&sort_order=asc").get_json()
    amounts = [t["amount"] for t in res_sort["transactions"]]
    assert amounts == [120.0, 500.0, 12000.0]


def test_dashboard_and_monthly_calculations(client):
    """Dashboard KPIs and category breakdown reflect actual SQLite transactions."""
    salary_id = _get_category_id(client, "Salary", "income")
    food_id = _get_category_id(client, "Food", "expense")
    shopping_id = _get_category_id(client, "Shopping", "expense")

    client.post(
        "/api/transactions",
        json={"title": "Salary", "amount": 30000, "type": "income", "category_id": salary_id, "date": "2026-12-01"},
    )
    client.post(
        "/api/transactions",
        json={"title": "Groceries", "amount": 2500, "type": "expense", "category_id": food_id, "date": "2026-12-04"},
    )
    client.post(
        "/api/transactions",
        json={"title": "Jacket", "amount": 1500, "type": "expense", "category_id": shopping_id, "date": "2026-11-20"},
    )

    dash = client.get("/api/dashboard?month=12&year=2026").get_json()
    assert dash["total_income"] == 30000.0
    assert dash["total_expenses"] == 4000.0
    assert dash["total_balance"] == 26000.0
    assert dash["current_month_expenses"] == 2500.0
    assert len(dash["expense_by_category"]) == 2
    assert len(dash["monthly_series"]) == 6


def test_budget_calculations_and_alerts(client):
    """Overall and category budgets compute spent, remaining, %, 80% warning, and >100% alert."""
    food_id = _get_category_id(client, "Food", "expense")
    travel_id = _get_category_id(client, "Transportation", "expense")

    # Set overall monthly budget = 10000
    assert client.post(
        "/api/budgets",
        json={"month": 12, "year": 2026, "amount": 10000, "category_id": None},
    ).status_code == 200

    # Set Food budget = 2000, Transportation budget = 1000
    assert client.post(
        "/api/budgets",
        json={"month": 12, "year": 2026, "amount": 2000, "category_id": food_id},
    ).status_code == 200
    assert client.post(
        "/api/budgets",
        json={"month": 12, "year": 2026, "amount": 1000, "category_id": travel_id},
    ).status_code == 200

    # Spend 1700 on Food (85% -> warning) and 1200 on Transportation (120% -> exceeded)
    # Total spent = 2900 / 10000 overall (29% -> normal)
    client.post(
        "/api/transactions",
        json={"title": "Food bulk", "amount": 1700, "type": "expense", "category_id": food_id, "date": "2026-12-06"},
    )
    client.post(
        "/api/transactions",
        json={"title": "Flight", "amount": 1200, "type": "expense", "category_id": travel_id, "date": "2026-12-07"},
    )

    budgets = client.get("/api/budgets?month=12&year=2026").get_json()
    overall = budgets["overall_budget"]
    assert overall["spent_amount"] == 2900.0
    assert overall["remaining_amount"] == 7100.0
    assert overall["percentage"] == 29.0
    assert overall["status"] == "normal"

    by_name = {b["category_name"]: b for b in budgets["category_budgets"]}
    assert by_name["Food"]["percentage"] == 85.0
    assert by_name["Food"]["status"] == "warning"
    assert by_name["Food"]["remaining_amount"] == 300.0

    assert by_name["Transportation"]["percentage"] == 120.0
    assert by_name["Transportation"]["status"] == "exceeded"
    assert by_name["Transportation"]["remaining_amount"] == -200.0


def test_reports_and_csv_export(client):
    """Reports endpoint and CSV export return accurate filtered financial summaries."""
    salary_id = _get_category_id(client, "Salary", "income")
    food_id = _get_category_id(client, "Food", "expense")

    client.post(
        "/api/transactions",
        json={"title": "Stipend", "amount": 10000, "type": "income", "category_id": salary_id, "date": "2026-12-01"},
    )
    client.post(
        "/api/transactions",
        json={"title": "Dinner", "amount": 2000, "type": "expense", "category_id": food_id, "date": "2026-12-02"},
    )

    rep = client.get("/api/reports?month=12&year=2026").get_json()
    assert rep["total_income"] == 10000.0
    assert rep["total_expense"] == 2000.0
    assert rep["net_savings"] == 8000.0
    assert rep["savings_rate"] == 80.0
    assert rep["expense_categories"][0]["category_name"] == "Food"
    assert rep["expense_categories"][0]["percentage"] == 100.0
    assert len(rep["monthly_trends"]) == 12

    csv_res = client.get("/api/export/csv?month=12&year=2026")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.content_type

    rows = list(csv.reader(io.StringIO(csv_res.data.decode("utf-8"))))
    assert rows[0] == ["ID", "Date", "Title", "Type", "Category", "Amount", "Description"]
    assert len(rows) == 3


def test_custom_category_and_persistence_across_restart(db_file):
    """Data written to SQLite persists after creating a fresh Flask app instance."""
    app1 = create_app(db_path=db_file)
    with app1.test_client() as c1:
        cat_res = c1.post(
            "/api/categories",
            json={"name": "Subscriptions", "type": "expense", "color": "#0f766e"},
        )
        assert cat_res.status_code == 201
        sub_id = cat_res.get_json()["category"]["id"]

        tx_res = c1.post(
            "/api/transactions",
            json={
                "title": "Cloud Hosting",
                "amount": 499,
                "type": "expense",
                "category_id": sub_id,
                "date": "2026-12-10",
            },
        )
        assert tx_res.status_code == 201

    # Simulate application restart with a brand new Flask instance pointing to same SQLite file
    app2 = create_app(db_path=db_file)
    with app2.test_client() as c2:
        tx_list = c2.get("/api/transactions").get_json()
        assert tx_list["count"] == 1
        assert tx_list["transactions"][0]["title"] == "Cloud Hosting"
        assert tx_list["transactions"][0]["category_name"] == "Subscriptions"

        # Default category deletion must be blocked
        food_id = _get_category_id(c2, "Food", "expense")
        assert c2.delete(f"/api/categories/{food_id}").status_code == 400


def test_query_param_validation_and_category_protection(client):
    """Invalid query params return 400; duplicate/used categories are protected; CSV honors sort."""
    assert client.get("/api/transactions?month=abc").status_code == 400
    assert client.get("/api/dashboard?year=bad").status_code == 400
    assert client.get("/api/export/csv?category_id=xyz").status_code == 400

    # Duplicate category returns 409; category in use cannot be deleted
    c_res = client.post(
        "/api/categories",
        json={"name": "Gym", "type": "expense", "color": "#0f766e"},
    )
    assert c_res.status_code == 201
    gym_id = c_res.get_json()["category"]["id"]

    dup_res = client.post(
        "/api/categories",
        json={"name": "Gym", "type": "expense", "color": "#0f766e"},
    )
    assert dup_res.status_code == 409

    client.post(
        "/api/transactions",
        json={"title": "Membership", "amount": 1500, "type": "expense", "category_id": gym_id, "date": "2026-12-02"},
    )
    client.post(
        "/api/transactions",
        json={"title": "Protein", "amount": 500, "type": "expense", "category_id": gym_id, "date": "2026-12-03"},
    )
    assert client.delete(f"/api/categories/{gym_id}").status_code == 400

    # CSV export respects sort_by=amount&sort_order=asc
    csv_res = client.get("/api/export/csv?sort_by=amount&sort_order=asc")
    assert csv_res.status_code == 200
    rows = list(csv.reader(io.StringIO(csv_res.data.decode("utf-8"))))
    assert [r[2] for r in rows[1:]] == ["Protein", "Membership"]
