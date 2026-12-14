"""
app.py - Flask Backend for Expense Tracker Application (SEPM AAT-2)

Provides HTML page routes and RESTful JSON/CSV API endpoints for managing
transactions, categories, monthly budgets, dashboard summaries, and reports.
"""

import csv
import io
import math
import re
import sqlite3
from datetime import datetime
from flask import Flask, Response, jsonify, render_template, request

import database as db


HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _parse_positive_amount(raw_value):
    """Parse and validate a positive finite float amount."""
    if raw_value is None or str(raw_value).strip() == "":
        return None, "Amount is required."
    try:
        amount = float(raw_value)
    except (TypeError, ValueError):
        return None, "Amount must be a valid number."
    if not math.isfinite(amount) or amount <= 0:
        return None, "Amount must be a positive number greater than 0."
    return round(amount, 2), None


def _validate_date(date_str):
    """Validate YYYY-MM-DD date string."""
    if not date_str or not isinstance(date_str, str):
        return None, "Date is required."
    cleaned = date_str.strip()
    try:
        datetime.strptime(cleaned, "%Y-%m-%d")
    except ValueError:
        return None, "Date must be in YYYY-MM-DD format."
    return cleaned, None


def _parse_optional_int(raw_value, field_name, min_val=None, max_val=None):
    """Parse an optional integer query parameter safely."""
    if raw_value is None or str(raw_value).strip() == "":
        return None, None
    try:
        val = int(str(raw_value).strip())
    except ValueError:
        return None, f"Invalid {field_name} parameter."
    if min_val is not None and val < min_val:
        return None, f"{field_name.capitalize()} must be >= {min_val}."
    if max_val is not None and val > max_val:
        return None, f"{field_name.capitalize()} must be <= {max_val}."
    return val, None


def _validate_transaction_payload(data, db_path):
    """Validate transaction payload for create and update requests."""
    if not isinstance(data, dict):
        return None, "Invalid JSON payload."

    title = str(data.get("title") or "").strip()
    if not title:
        return None, "Transaction title is required."
    if len(title) > 120:
        return None, "Transaction title must be 120 characters or fewer."

    amount, err = _parse_positive_amount(data.get("amount"))
    if err:
        return None, err

    tx_type = str(data.get("type") or "").strip().lower()
    if tx_type not in ("income", "expense"):
        return None, "Transaction type must be 'income' or 'expense'."

    raw_cat_id = data.get("category_id")
    try:
        category_id = int(raw_cat_id)
    except (TypeError, ValueError):
        return None, "A valid category is required."

    category = db.get_category_by_id(db_path, category_id)
    if not category:
        return None, "Selected category does not exist."
    if category["type"] != tx_type:
        return None, f"Selected category '{category['name']}' does not belong to {tx_type}."

    date_val, err = _validate_date(data.get("date"))
    if err:
        return None, err

    description = str(data.get("description") or "").strip()
    if len(description) > 500:
        return None, "Description must be 500 characters or fewer."

    return {
        "title": title,
        "amount": amount,
        "type": tx_type,
        "category_id": category_id,
        "date": date_val,
        "description": description,
    }, None


def create_app(db_path=None):
    """Application factory for Flask app (supports isolated test databases)."""
    app = Flask(__name__)
    target_db = db_path or db.DEFAULT_DB_PATH
    app.config["DATABASE_PATH"] = target_db

    # Ensure database tables and default categories exist on startup
    db.init_db(target_db)

    # ------------------------------------------------------------------
    # Page Routes
    # ------------------------------------------------------------------

    @app.route("/")
    def index():
        return render_template("index.html", active_page="dashboard")

    @app.route("/transactions")
    def transactions_page():
        return render_template("transactions.html", active_page="transactions")

    @app.route("/add-transaction")
    def add_transaction_page():
        return render_template("add_transaction.html", active_page="add_transaction")

    @app.route("/categories")
    def categories_page():
        return render_template("categories.html", active_page="categories")

    @app.route("/budgets")
    def budgets_page():
        return render_template("budgets.html", active_page="budgets")

    @app.route("/reports")
    def reports_page():
        return render_template("reports.html", active_page="reports")

    @app.route("/about")
    def about_page():
        return render_template("about.html", active_page="about")

    # ------------------------------------------------------------------
    # Dashboard API
    # ------------------------------------------------------------------

    @app.route("/api/dashboard", methods=["GET"])
    def api_dashboard():
        month, err = _parse_optional_int(request.args.get("month"), "month", 1, 12)
        if err:
            return jsonify({"error": err}), 400
        year, err = _parse_optional_int(request.args.get("year"), "year", 2000, 2100)
        if err:
            return jsonify({"error": err}), 400
        summary = db.get_dashboard_summary(app.config["DATABASE_PATH"], month=month, year=year)
        return jsonify(summary), 200

    # ------------------------------------------------------------------
    # Transactions API
    # ------------------------------------------------------------------

    @app.route("/api/transactions", methods=["GET"])
    def api_list_transactions():
        search = request.args.get("search", default="", type=str)
        tx_type = request.args.get("type", default="", type=str)
        category_id, err = _parse_optional_int(request.args.get("category_id"), "category_id", 1)
        if err:
            return jsonify({"error": err}), 400
        start_date = request.args.get("start_date", default="", type=str)
        end_date = request.args.get("end_date", default="", type=str)
        month, err = _parse_optional_int(request.args.get("month"), "month", 1, 12)
        if err:
            return jsonify({"error": err}), 400
        year, err = _parse_optional_int(request.args.get("year"), "year", 2000, 2100)
        if err:
            return jsonify({"error": err}), 400
        sort_by = request.args.get("sort_by", default="date", type=str)
        sort_order = request.args.get("sort_order", default="desc", type=str)

        rows = db.get_transactions(
            app.config["DATABASE_PATH"],
            search=search or None,
            tx_type=tx_type or None,
            category_id=category_id,
            start_date=start_date or None,
            end_date=end_date or None,
            month=month,
            year=year,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        return jsonify({"transactions": rows, "count": len(rows)}), 200

    @app.route("/api/transactions", methods=["POST"])
    def api_create_transaction():
        data = request.get_json(silent=True)
        cleaned, err = _validate_transaction_payload(data, app.config["DATABASE_PATH"])
        if err:
            return jsonify({"error": err}), 400

        created = db.create_transaction(
            app.config["DATABASE_PATH"],
            title=cleaned["title"],
            amount=cleaned["amount"],
            tx_type=cleaned["type"],
            category_id=cleaned["category_id"],
            date=cleaned["date"],
            description=cleaned["description"],
        )
        return jsonify({"message": "Transaction added successfully.", "transaction": created}), 201

    @app.route("/api/transactions/<int:tx_id>", methods=["GET"])
    def api_get_transaction(tx_id):
        tx = db.get_transaction_by_id(app.config["DATABASE_PATH"], tx_id)
        if not tx:
            return jsonify({"error": "Transaction not found."}), 404
        return jsonify({"transaction": tx}), 200

    @app.route("/api/transactions/<int:tx_id>", methods=["PUT"])
    def api_update_transaction(tx_id):
        existing = db.get_transaction_by_id(app.config["DATABASE_PATH"], tx_id)
        if not existing:
            return jsonify({"error": "Transaction not found."}), 404

        data = request.get_json(silent=True)
        cleaned, err = _validate_transaction_payload(data, app.config["DATABASE_PATH"])
        if err:
            return jsonify({"error": err}), 400

        updated = db.update_transaction(
            app.config["DATABASE_PATH"],
            tx_id=tx_id,
            title=cleaned["title"],
            amount=cleaned["amount"],
            tx_type=cleaned["type"],
            category_id=cleaned["category_id"],
            date=cleaned["date"],
            description=cleaned["description"],
        )
        return jsonify({"message": "Transaction updated successfully.", "transaction": updated}), 200

    @app.route("/api/transactions/<int:tx_id>", methods=["DELETE"])
    def api_delete_transaction(tx_id):
        deleted = db.delete_transaction(app.config["DATABASE_PATH"], tx_id)
        if not deleted:
            return jsonify({"error": "Transaction not found."}), 404
        return jsonify({"message": "Transaction deleted successfully."}), 200

    # ------------------------------------------------------------------
    # Categories API
    # ------------------------------------------------------------------

    @app.route("/api/categories", methods=["GET"])
    def api_list_categories():
        cat_type = request.args.get("type", default=None, type=str)
        include_stats = request.args.get("include_stats", default="0", type=str) == "1"
        categories = db.get_categories(
            app.config["DATABASE_PATH"],
            cat_type=cat_type,
            include_stats=include_stats,
        )
        return jsonify({"categories": categories}), 200

    @app.route("/api/categories", methods=["POST"])
    def api_create_category():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "Invalid JSON payload."}), 400

        name = str(data.get("name") or "").strip()
        if not name:
            return jsonify({"error": "Category name is required."}), 400
        if len(name) > 50:
            return jsonify({"error": "Category name must be 50 characters or fewer."}), 400

        cat_type = str(data.get("type") or "").strip().lower()
        if cat_type not in ("income", "expense"):
            return jsonify({"error": "Category type must be 'income' or 'expense'."}), 400

        color = str(data.get("color") or "#0F766E").strip()
        if not HEX_COLOR_RE.match(color):
            color = "#0F766E"

        try:
            created = db.create_category(app.config["DATABASE_PATH"], name, cat_type, color)
        except sqlite3.IntegrityError:
            return jsonify({"error": f"A {cat_type} category named '{name}' already exists."}), 409

        return jsonify({"message": "Category created successfully.", "category": created}), 201

    @app.route("/api/categories/<int:cat_id>", methods=["DELETE"])
    def api_delete_category(cat_id):
        success, msg = db.delete_category(app.config["DATABASE_PATH"], cat_id)
        if not success:
            status = 404 if "not found" in msg.lower() else 400
            return jsonify({"error": msg}), status
        return jsonify({"message": msg}), 200

    # ------------------------------------------------------------------
    # Budgets API
    # ------------------------------------------------------------------

    @app.route("/api/budgets", methods=["GET"])
    def api_get_budgets():
        now = datetime.now()
        month = request.args.get("month", default=now.month, type=int)
        year = request.args.get("year", default=now.year, type=int)
        if not (1 <= month <= 12) or not (2000 <= year <= 2100):
            return jsonify({"error": "Valid month (1-12) and year (2000-2100) are required."}), 400

        result = db.get_budgets_with_spending(app.config["DATABASE_PATH"], month, year)
        return jsonify(result), 200

    @app.route("/api/budgets", methods=["POST"])
    def api_upsert_budget():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "Invalid JSON payload."}), 400

        try:
            month = int(data.get("month"))
            year = int(data.get("year"))
        except (TypeError, ValueError):
            return jsonify({"error": "Valid month and year are required."}), 400

        if not (1 <= month <= 12) or not (2000 <= year <= 2100):
            return jsonify({"error": "Month must be 1-12 and year must be 2000-2100."}), 400

        amount, err = _parse_positive_amount(data.get("amount"))
        if err:
            return jsonify({"error": err}), 400

        raw_cat_id = data.get("category_id")
        category_id = None
        if raw_cat_id is not None and str(raw_cat_id).strip() != "":
            try:
                category_id = int(raw_cat_id)
            except (TypeError, ValueError):
                return jsonify({"error": "Invalid category ID."}), 400

            category = db.get_category_by_id(app.config["DATABASE_PATH"], category_id)
            if not category:
                return jsonify({"error": "Selected category does not exist."}), 400
            if category["type"] != "expense":
                return jsonify({"error": "Budgets can only be set for expense categories."}), 400

        saved = db.upsert_budget(
            app.config["DATABASE_PATH"],
            month=month,
            year=year,
            amount=amount,
            category_id=category_id,
        )
        return jsonify({"message": "Budget saved successfully.", "budget": saved}), 200

    @app.route("/api/budgets/<int:budget_id>", methods=["DELETE"])
    def api_delete_budget(budget_id):
        deleted = db.delete_budget(app.config["DATABASE_PATH"], budget_id)
        if not deleted:
            return jsonify({"error": "Budget not found."}), 404
        return jsonify({"message": "Budget removed successfully."}), 200

    # ------------------------------------------------------------------
    # Reports & CSV Export API
    # ------------------------------------------------------------------

    @app.route("/api/reports", methods=["GET"])
    def api_reports():
        now = datetime.now()
        month_param = request.args.get("month", default="", type=str).strip()
        year = request.args.get("year", default=now.year, type=int)

        month = None
        if month_param != "":
            try:
                month = int(month_param)
            except ValueError:
                return jsonify({"error": "Invalid month parameter."}), 400
            if not (1 <= month <= 12):
                return jsonify({"error": "Month must be between 1 and 12."}), 400

        if not (2000 <= year <= 2100):
            return jsonify({"error": "Year must be between 2000 and 2100."}), 400

        report = db.get_reports_data(app.config["DATABASE_PATH"], month=month, year=year)
        return jsonify(report), 200

    @app.route("/api/export/csv", methods=["GET"])
    def api_export_csv():
        search = request.args.get("search", default="", type=str)
        tx_type = request.args.get("type", default="", type=str)
        category_id, err = _parse_optional_int(request.args.get("category_id"), "category_id", 1)
        if err:
            return jsonify({"error": err}), 400
        start_date = request.args.get("start_date", default="", type=str)
        end_date = request.args.get("end_date", default="", type=str)
        month, err = _parse_optional_int(request.args.get("month"), "month", 1, 12)
        if err:
            return jsonify({"error": err}), 400
        year, err = _parse_optional_int(request.args.get("year"), "year", 2000, 2100)
        if err:
            return jsonify({"error": err}), 400
        sort_by = request.args.get("sort_by", default="date", type=str)
        sort_order = request.args.get("sort_order", default="desc", type=str)

        rows = db.get_transactions(
            app.config["DATABASE_PATH"],
            search=search or None,
            tx_type=tx_type or None,
            category_id=category_id,
            start_date=start_date or None,
            end_date=end_date or None,
            month=month,
            year=year,
            sort_by=sort_by,
            sort_order=sort_order,
        )

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["ID", "Date", "Title", "Type", "Category", "Amount", "Description"])
        for tx in rows:
            writer.writerow(
                [
                    tx["id"],
                    tx["date"],
                    tx["title"],
                    tx["type"].capitalize(),
                    tx["category_name"],
                    f"{tx['amount']:.2f}",
                    tx["description"],
                ]
            )

        csv_content = output.getvalue()
        output.close()

        filename_parts = ["expenses_export"]
        if year is not None:
            filename_parts.append(str(year))
        if month is not None:
            filename_parts.append(f"m{month:02d}")
        filename = "_".join(filename_parts) + ".csv"

        return Response(
            csv_content,
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    # ------------------------------------------------------------------
    # Error Handlers
    # ------------------------------------------------------------------

    @app.errorhandler(404)
    def handle_404(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Endpoint not found."}), 404
        return render_template("index.html", active_page="dashboard"), 404

    @app.errorhandler(500)
    def handle_500(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Internal server error."}), 500
        return "Internal Server Error", 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
