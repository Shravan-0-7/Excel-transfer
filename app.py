import csv
import io
import os
import re

import mysql.connector
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, send_file
from mysql.connector import Error
from openpyxl import Workbook, load_workbook

load_dotenv()  #Load dotenv

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 15 * 1024 * 1024

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306")) # Select port number 3306
DB_USER = os.getenv("DB_USER", "root")# Give DB username
DB_PASSWORD = os.getenv("DB_PASSWORD", "") # Give DB Password
DB_NAME = os.getenv("DB_NAME", "dataforge_db") #Give DB Name


def get_server_connection(): # Get Server connection established
    return mysql.connector.connect(
        host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASSWORD
    )


def get_connection(): # Get Database Info
    return mysql.connector.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
    )


def quote_identifier(identifier): # Validation
    # Only identifiers matching this conservative pattern are accepted.
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", identifier or ""):
        raise ValueError(
            "Use a name starting with a letter and containing only letters, "
            "numbers, and underscores (maximum 64 characters)."
        )
    return f"`{identifier}`"


def initialize_database(): # Establishment of DB
    conn = get_server_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}` "
            "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
        cur.close()
    finally:
        conn.close() # Connection close

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS `_dataforge_import_history` (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                table_name VARCHAR(64) NOT NULL,
                action VARCHAR(30) NOT NULL,
                rows_affected INT NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """) # Table Create
        conn.commit()
        cur.close()
    finally:
        conn.close()


def parse_pasted_data(raw):
    raw = (raw or "").strip()
    if not raw:
        raise ValueError("Paste your Excel data first.")

    # Excel copies cells as tab-separated text. Remove blank trailing lines.
    lines = [line for line in raw.splitlines() if line.strip()]
    if len(lines) < 2:
        raise ValueError("Include a header row and at least one data row.")

    reader = csv.reader(lines, delimiter="\t", quotechar='"')
    rows = [row for row in reader]
    headers = [str(h).strip() for h in rows[0]]

    if not headers or any(not h for h in headers):
        raise ValueError("Column names cannot be empty.")
    if len({h.lower() for h in headers}) != len(headers):
        raise ValueError("Column names must be unique (ignoring uppercase/lowercase).")
    if any(h.lower() == "record_id" for h in headers):
        raise ValueError(
            "Record_ID is reserved by DataForge. Please rename that Excel column."
        )
    if len(headers) > 100:
        raise ValueError("A maximum of 100 columns is supported.")

    for h in headers: #Check headers
        if len(h) > 64 or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", h):
            raise ValueError(
                f"Invalid column name '{h}'. Use a letter first, "
                "then letters, numbers, or underscores."
            )

    cleaned = []
    for row_number, row in enumerate(rows[1:], start=2):
        # Pad short rows; reject rows wider than the header.
        if len(row) > len(headers):
            raise ValueError(f"Row {row_number} has more values than the header row.")
        row = row + [""] * (len(headers) - len(row))
        cleaned.append(
            [value.strip() if isinstance(value, str) else value for value in row]
        )

    if not cleaned:
        raise ValueError("There are no data rows to import.")
    if len(cleaned) > 10000:
        raise ValueError("A maximum of 10,000 rows is supported per import.")

    return headers, cleaned


def infer_mysql_type(values):
    nonempty = [
        str(v).strip() for v in values if v is not None and str(v).strip() != ""
    ]

    if not nonempty:
        return "TEXT"
    if all(re.fullmatch(r"[-+]?\d+", v) for v in nonempty):
        return "BIGINT"
    if all(re.fullmatch(r"[-+]?(?:\d+\.\d*|\d*\.\d+)", v) for v in nonempty):
        return "DECIMAL(18,4)"
    if all(v.lower() in ("true", "false") for v in nonempty):
        return "BOOLEAN"

    return "TEXT"


def record_history(table_name, action, rows_affected): #record history
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO `_dataforge_import_history` "
            "(table_name, action, rows_affected) VALUES (%s, %s, %s)",
            (table_name, action, rows_affected),
        )
        conn.commit()
        cur.close()
    finally:
        conn.close()


@app.route("/") #API to start Front end
def index():
    return render_template("index.html")


@app.get("/api/health")
def health():
    try:
        conn = get_connection()
        conn.close()
        return jsonify({"connected": True, "database": DB_NAME})
    except Error:
        app.logger.exception("Database health check failed")
        return (
            jsonify(
                {
                    "connected": False,
                    "error": "Database connection failed.",
                    "database": DB_NAME,
                }
            ),
            503,
        )


@app.post("/api/preview")
def preview():
    try:
        headers, rows = parse_pasted_data(request.json.get("data", ""))
        return jsonify(
            {
                "headers": headers,
                "rows": rows[:100],
                "total_rows": len(rows),
                "message": (
                    f"Preview ready: {len(rows)} data row(s), "
                    f"{len(headers)} column(s)."
                ),
            }
        )
    except (ValueError, AttributeError) as exc:
        return jsonify({"error": str(exc)}), 400


@app.post("/api/tables") #API for Tables
def create_table():
    payload = request.get_json(silent=True) or {}
    table_name = (payload.get("table_name") or "").strip()

    try:
        quoted_table = quote_identifier(table_name)
        headers, rows = parse_pasted_data(payload.get("data", ""))

        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute("SHOW TABLES")
            existing = {row[0].lower() for row in cur.fetchall()}

            if table_name.lower() in existing:
                return (
                    jsonify(
                        {
                            "error": (
                                f"Table '{table_name}' already exists. "
                                "Choose another name."
                            )
                        }
                    ),
                    409,
                )

            column_definitions = [
                "`Record_ID` BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY"
            ]

            for index, header in enumerate(headers):
                values = [row[index] for row in rows]
                mysql_type = infer_mysql_type(values)
                column_definitions.append(
                    f"{quote_identifier(header)} {mysql_type} NULL"
                )

            cur.execute(
                f"CREATE TABLE {quoted_table} " f"({', '.join(column_definitions)})"
            )

            columns_sql = ", ".join(quote_identifier(h) for h in headers)
            placeholders = ", ".join(["%s"] * len(headers))
            insert_sql = (
                f"INSERT INTO {quoted_table} "
                f"({columns_sql}) VALUES ({placeholders})"
            )

            normalized = [
                [None if str(v).strip() == "" else v for v in row] for row in rows
            ]

            cur.executemany(insert_sql, normalized)
            conn.commit()
            cur.close()

        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

        record_history(table_name, "CREATE", len(rows))

        return (
            jsonify(
                {
                    "message": f"Table '{table_name}' created successfully.",
                    "table_name": table_name,
                    "rows_inserted": len(rows),
                    "columns": headers,
                }
            ),
            201,
        ) #Message after the creation of table

    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Error:
        app.logger.exception("Database error during table creation")
        return jsonify({"error": "A database error occurred."}), 500
    except Exception:
        app.logger.exception("Table creation failed")
        return jsonify({"error": "An internal server error occurred."}), 500


@app.get("/api/tables")
def list_tables():
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SHOW TABLES")

        names = [r[0] for r in cur.fetchall() if r[0] != "_dataforge_import_history"]

        tables = []

        for name in names:
            qname = quote_identifier(name)
            cur.execute(f"SELECT COUNT(*) FROM {qname}")
            count = cur.fetchone()[0]

            cur.execute(f"SHOW COLUMNS FROM {qname}")
            columns = [r[0] for r in cur.fetchall()]

            tables.append(
                {
                    "name": name,
                    "rows": count,
                    "columns": columns,
                }
            )

        cur.close()
        conn.close()

        return jsonify({"tables": tables})

    except Error:
        app.logger.exception("Could not list database tables")
        return jsonify({"error": "Could not retrieve database tables."}), 500


@app.get("/api/tables/<table_name>")
def get_table(table_name):
    try:
        qname = quote_identifier(table_name)
        conn = get_connection()
        cur = conn.cursor(dictionary=True)

        cur.execute(f"SHOW COLUMNS FROM {qname}")
        columns = [r["Field"] for r in cur.fetchall()]

        cur.execute(f"SELECT * FROM {qname} ORDER BY `Record_ID` LIMIT 500")
        rows = cur.fetchall()

        cur.close()
        conn.close()

        # Convert decimals/dates to JSON-friendly strings.
        safe_rows = [
            {
                k: (
                    v.isoformat()
                    if hasattr(v, "isoformat")
                    else (
                        str(v)
                        if v is not None and not isinstance(v, (int, float, bool))
                        else v
                    )
                )
                for k, v in row.items()
            }
            for row in rows
        ]

        return jsonify(
            {
                "table_name": table_name,
                "columns": columns,
                "rows": safe_rows,
            }
        )

    except Error:
        app.logger.exception("Could not retrieve table")
        return jsonify({"error": "Could not retrieve the requested table."}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@app.delete("/api/tables/<table_name>")
def delete_table(table_name):
    try:
        qname = quote_identifier(table_name)
        conn = get_connection()
        cur = conn.cursor()

        cur.execute(f"DROP TABLE {qname}")
        conn.commit()

        cur.close()
        conn.close()

        record_history(table_name, "DELETE", 0)

        return jsonify({"message": f"Table '{table_name}' deleted."})

    except Error:
        app.logger.exception("Could not delete database table")
        return jsonify({"error": "Could not delete the requested table."}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@app.get("/api/history")
def history():
    try:
        conn = get_connection()
        cur = conn.cursor(dictionary=True)

        cur.execute("""
            SELECT table_name, action, rows_affected, created_at
            FROM `_dataforge_import_history`
            ORDER BY id DESC LIMIT 100
        """)

        records = cur.fetchall()

        cur.close()
        conn.close()

        for row in records:
            row["created_at"] = row["created_at"].strftime("%Y-%m-%d %H:%M:%S")

        return jsonify({"history": records})

    except Error:
        app.logger.exception("Could not retrieve import history")
        return jsonify({"error": "Could not retrieve import history."}), 500


@app.get("/api/export/<table_name>")
def export_table(table_name):
    try:
        qname = quote_identifier(table_name)
        conn = get_connection()
        cur = conn.cursor()

        cur.execute(f"SELECT * FROM {qname} ORDER BY `Record_ID`")
        rows = cur.fetchall()
        headers = [desc[0] for desc in cur.description]

        cur.close()
        conn.close()

        workbook = Workbook()
        sheet = workbook.active
        sheet.title = table_name[:31]
        sheet.append(headers)

        for row in rows:
            sheet.append([str(v) if v is not None else "" for v in row])

        output = io.BytesIO()
        workbook.save(output)
        output.seek(0)

        record_history(table_name, "EXPORT", len(rows))

        return send_file(
            output,
            as_attachment=True,
            download_name=f"{table_name}.xlsx",
            mimetype=(
                "application/vnd.openxmlformats-officedocument." "spreadsheetml.sheet"
            ),
        )

    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Error:
        app.logger.exception("Could not export database table")
        return jsonify({"error": "Could not export the requested table."}), 500


@app.post("/api/reimport/<table_name>")
def reimport_table(table_name):
    try:
        qname = quote_identifier(table_name)
        uploaded = request.files.get("file")

        if not uploaded or not uploaded.filename.lower().endswith(".xlsx"):
            return (
                jsonify({"error": "Choose an .xlsx file exported from DataForge."}),
                400,
            )

        workbook = load_workbook(uploaded, data_only=True, read_only=True)
        sheet = workbook.active
        data_rows = list(sheet.iter_rows(values_only=True))

        if len(data_rows) < 2:
            return (
                jsonify(
                    {
                        "error": (
                            "The Excel file must contain a header "
                            "and at least one record."
                        )
                    }
                ),
                400,
            )

        headers = [str(h).strip() if h is not None else "" for h in data_rows[0]]

        if "Record_ID" not in headers:
            return (
                jsonify(
                    {
                        "error": (
                            "Record_ID column is required. Export the table "
                            "from DataForge so records can be matched safely."
                        )
                    }
                ),
                400,
            )

        conn = get_connection()

        try:
            cur = conn.cursor()
            cur.execute(f"SHOW COLUMNS FROM {qname}")
            db_columns = [r[0] for r in cur.fetchall()]

            if headers != db_columns:
                return (
                    jsonify(
                        {
                            "error": (
                                "Excel columns/order do not match the database "
                                "table. Do not rename, remove, or reorder columns."
                            )
                        }
                    ),
                    400,
                )

            update_columns = [h for h in headers if h != "Record_ID"]

            set_clause = ", ".join(
                f"{quote_identifier(h)} = %s" for h in update_columns
            )

            update_sql = f"UPDATE {qname} SET {set_clause} " "WHERE `Record_ID` = %s"

            updates = 0

            for row in data_rows[1:]:
                if not row or row[0] is None:
                    continue

                record_id = row[headers.index("Record_ID")]
                values = [row[headers.index(h)] for h in update_columns]

                cur.execute(update_sql, tuple(values + [record_id]))
                updates += cur.rowcount

            conn.commit()

        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

        record_history(table_name, "RE-IMPORT", updates)

        return jsonify(
            {
                "message": (f"Re-import complete. {updates} record(s) updated."),
                "updated": updates,
            }
        )

    except (ValueError, Error):
        app.logger.exception("Database or validation error during Excel re-import")
        return jsonify({"error": "Could not re-import the Excel file."}), 400
    except Exception:
        app.logger.exception("Excel re-import failed")
        return jsonify({"error": "Could not process the Excel file."}), 500


if __name__ == "__main__":
    try:
        initialize_database()
        print(f"DataForge database '{DB_NAME}' is ready.")

    except Error as exc:
        print("\nCould not connect to MySQL.")
        print(
            "Check that MySQL Server is running and your .env credentials are correct."
        )
        print(f"Details: {exc}")
        raise SystemExit(1)

    app.run(host="127.0.0.1", port=5000, debug=False)
