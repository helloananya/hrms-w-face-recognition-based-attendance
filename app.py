import os
import time
from datetime import date, datetime, timedelta
from functools import wraps

import pytz
from dotenv import load_dotenv
from flask import (
    Flask, flash, jsonify, redirect, render_template, request, session, url_for,
)
from flask_cors import CORS
from mysql.connector import pooling
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()

app = Flask(__name__)
CORS(app)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "change-this-in-production")

# Time zone configuration
IST = pytz.timezone('Asia/Kolkata')

# ── Database ──────────────────────────────────────────────────────────

db_config = {
    "host": os.getenv("DB_HOST", "localhost"),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "hrms_data"),
}


def create_pool(retries=30, delay=2):
    for attempt in range(retries):
        try:
            return pooling.MySQLConnectionPool(pool_name="hrms", pool_size=5, **db_config)
        except Exception:
            if attempt < retries - 1:
                print(f"Waiting for database... ({attempt + 1}/{retries})")
                time.sleep(delay)
            else:
                raise


pool = create_pool()


def get_db():
    return pool.get_connection()


# ── Face Service ──────────────────────────────────────────────────────

from face_service import FaceService

face_svc = FaceService(
    model_name=os.getenv("FACE_MODEL", "buffalo_l"),
    threshold=float(os.getenv("FACE_THRESHOLD", "0.4")),
)


def rebuild_faiss():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, face_embedding FROM employees WHERE face_embedding IS NOT NULL")
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    face_svc.build_index([(row[1], row[0]) for row in rows])
    print(f"FAISS index loaded with {len(rows)} enrolled face(s)")


# ── Template Filters ──────────────────────────────────────────────────


@app.template_filter("fmt_time")
def fmt_time(value):
    if value is None:
        return "-"
    if isinstance(value, timedelta):
        total = int(value.total_seconds())
        h, m = divmod(total // 60, 60)
        period = "AM" if h < 12 else "PM"
        h = h % 12 or 12
        return f"{h}:{m:02d} {period}"
    return str(value)


@app.template_filter("fmt_date")
def fmt_date(value):
    if value is None:
        return "-"
    if isinstance(value, date):
        return value.strftime("%d %b %Y")
    return str(value)


# ── Auth ──────────────────────────────────────────────────────────────


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def init_db():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM admin")
    if cursor.fetchone()[0] == 0:
        hashed = generate_password_hash("admin123")
        cursor.execute(
            "INSERT INTO admin (username, password) VALUES (%s, %s)", ("admin", hashed)
        )
        conn.commit()
        print("Default admin created (admin / admin123)")
    cursor.close()
    conn.close()


@app.route("/")
def home():
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        conn = get_db()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM admin WHERE username=%s", (username,))
        admin = cursor.fetchone()
        cursor.close()
        conn.close()
        if admin and check_password_hash(admin["password"], password):
            session["user_id"] = admin["id"]
            session["username"] = admin["username"]
            return redirect(url_for("dashboard"))
        flash("Invalid username or password", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ── Dashboard ─────────────────────────────────────────────────────────


@app.route("/dashboard")
@login_required
def dashboard():
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    cur.execute("SELECT COUNT(*) AS c FROM employees")
    total_emp = cur.fetchone()["c"]

    cur.execute("SELECT COUNT(*) AS c FROM employees WHERE face_embedding IS NOT NULL")
    enrolled = cur.fetchone()["c"]

    today = datetime.now(IST).date().isoformat()
    cur.execute("SELECT COUNT(*) AS c FROM attendance WHERE date=%s AND status='Present'", (today,))
    present = cur.fetchone()["c"]

    cur.execute("SELECT COUNT(*) AS c FROM attendance WHERE date=%s AND status='Absent'", (today,))
    absent = cur.fetchone()["c"]

    cur.execute("SELECT COUNT(*) AS c FROM attendance WHERE date=%s AND verified_by='face'", (today,))
    face_verified = cur.fetchone()["c"]

    cur.execute(
        "SELECT a.*, e.name AS employee_name, e.face_photo "
        "FROM attendance a JOIN employees e ON a.employee_id = e.id "
        "ORDER BY a.date DESC, a.id DESC LIMIT 10"
    )
    recent = cur.fetchall()

    cur.close()
    conn.close()
    return render_template(
        "dashboard.html",
        total_employees=total_emp, enrolled_faces=enrolled,
        present_today=present, absent_today=absent,
        face_verified=face_verified, recent_attendance=recent,
    )


# ── Employees ─────────────────────────────────────────────────────────


@app.route("/employees")
@login_required
def employees():
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    search = request.args.get("search", "")
    dept = request.args.get("department", "")

    query = "SELECT * FROM employees WHERE 1=1"
    params = []
    if search:
        query += " AND (name LIKE %s OR email LIKE %s)"
        params += [f"%{search}%", f"%{search}%"]
    if dept:
        query += " AND department=%s"
        params.append(dept)
    query += " ORDER BY id DESC"
    cur.execute(query, params)
    emp_list = cur.fetchall()

    cur.execute(
        "SELECT DISTINCT department FROM employees "
        "WHERE department IS NOT NULL AND department != '' ORDER BY department"
    )
    departments = [r["department"] for r in cur.fetchall()]

    cur.execute("SELECT COUNT(*) AS c FROM employees")
    total = cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) AS c FROM employees WHERE status='Active'")
    active = cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) AS c FROM employees WHERE face_embedding IS NOT NULL")
    enrolled = cur.fetchone()["c"]

    cur.close()
    conn.close()
    return render_template(
        "employees.html",
        employees=emp_list, departments=departments,
        total=total, active=active, enrolled=enrolled,
        search=search, selected_department=dept,
    )


@app.route("/employees/add", methods=["POST"])
@login_required
def add_employee():
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO employees (name, email, department, position) VALUES (%s,%s,%s,%s)",
        (request.form["name"], request.form["email"],
         request.form.get("department", ""), request.form.get("position", "")),
    )
    conn.commit()
    cur.close()
    conn.close()
    flash("Employee added. Now enroll their face.", "success")
    return redirect(url_for("employees"))


@app.route("/employees/edit/<int:id>", methods=["POST"])
@login_required
def edit_employee(id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "UPDATE employees SET name=%s, email=%s, department=%s, position=%s, status=%s WHERE id=%s",
        (request.form["name"], request.form["email"],
         request.form.get("department", ""), request.form.get("position", ""),
         request.form.get("status", "Active"), id),
    )
    conn.commit()
    cur.close()
    conn.close()
    flash("Employee updated", "success")
    return redirect(url_for("employees"))


@app.route("/employees/delete/<int:id>", methods=["POST"])
@login_required
def delete_employee(id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM attendance WHERE employee_id=%s", (id,))
    cur.execute("DELETE FROM employees WHERE id=%s", (id,))
    conn.commit()
    cur.close()
    conn.close()
    # Remove face photo
    photo_path = f"static/faces/{id}.jpg"
    if os.path.exists(photo_path):
        os.remove(photo_path)
    rebuild_faiss()
    flash("Employee deleted", "success")
    return redirect(url_for("employees"))


# ── Face Enrollment ───────────────────────────────────────────────────


@app.route("/employees/enroll-face/<int:id>", methods=["POST"])
@login_required
def enroll_face(id):
    data = request.get_json()
    if not data or "image" not in data:
        return jsonify(success=False, error="No image provided"), 400

    embedding, bbox = face_svc.get_embedding(data["image"])
    if embedding is None:
        return jsonify(success=False, error="No face detected. Ensure face is clearly visible."), 400

    # Crop and save face photo
    face_crop = face_svc.crop_face(data["image"], bbox)
    if face_crop:
        face_svc.save_face_photo(face_crop, id)

    # Store embedding in DB
    emb_bytes = face_svc.embedding_to_bytes(embedding)
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "UPDATE employees SET face_embedding=%s, face_photo=%s WHERE id=%s",
        (emb_bytes, f"faces/{id}.jpg", id),
    )
    conn.commit()
    cur.close()
    conn.close()

    # Rebuild FAISS index
    rebuild_faiss()

    return jsonify(success=True, message="Face enrolled successfully!")


@app.route("/employees/remove-face/<int:id>", methods=["POST"])
@login_required
def remove_face(id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE employees SET face_embedding=NULL, face_photo=NULL WHERE id=%s", (id,))
    conn.commit()
    cur.close()
    conn.close()
    photo_path = f"static/faces/{id}.jpg"
    if os.path.exists(photo_path):
        os.remove(photo_path)
    rebuild_faiss()
    flash("Face enrollment removed", "success")
    return redirect(url_for("employees"))


# ── Face Kiosk ────────────────────────────────────────────────────────


@app.route("/kiosk")
def kiosk():
    return render_template("kiosk.html")


@app.route("/kiosk/recognize", methods=["POST"])
def kiosk_recognize():
    data = request.get_json()
    if not data or "image" not in data:
        return jsonify(success=False, error="No image provided"), 400

    action = data.get("action", "check_in")

    embedding, bbox = face_svc.get_embedding(data["image"])
    if embedding is None:
        return jsonify(success=False, error="No face detected. Please look at the camera.")

    employee_id, score = face_svc.search(embedding)
    if employee_id is None:
        return jsonify(success=False, error="Face not recognized. Please contact admin.", confidence=round(score, 3))

    # Get employee info
    conn = get_db()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT id, name, face_photo FROM employees WHERE id=%s", (employee_id,))
    emp = cur.fetchone()
    if not emp:
        cur.close()
        conn.close()
        return jsonify(success=False, error="Employee not found in database.")

    today = datetime.now(IST).date().isoformat()
    now = datetime.now(IST)
    time_str = now.strftime("%I:%M %p")

    if action == "check_in":
        # Check if already checked in today
        cur.execute(
            "SELECT id FROM attendance WHERE employee_id=%s AND date=%s", (employee_id, today)
        )
        existing = cur.fetchone()
        if existing:
            cur.close()
            conn.close()
            return jsonify(
                success=False,
                error=f"{emp['name']} has already checked in today.",
                employee={"name": emp["name"], "photo": emp.get("face_photo")},
            )

        cur.execute(
            "INSERT INTO attendance (employee_id, date, check_in, status, verified_by) "
            "VALUES (%s, %s, %s, 'Present', 'face')",
            (employee_id, today, now.strftime("%H:%M:%S")),
        )
        conn.commit()
        msg = f"Checked in at {time_str}"

    else:  # check_out
        cur.execute(
            "SELECT id FROM attendance WHERE employee_id=%s AND date=%s", (employee_id, today)
        )
        existing = cur.fetchone()
        if not existing:
            cur.close()
            conn.close()
            return jsonify(
                success=False,
                error=f"{emp['name']} hasn't checked in today. Please check in first.",
                employee={"name": emp["name"], "photo": emp.get("face_photo")},
            )

        cur.execute(
            "UPDATE attendance SET check_out=%s WHERE employee_id=%s AND date=%s",
            (now.strftime("%H:%M:%S"), employee_id, today),
        )
        conn.commit()
        msg = f"Checked out at {time_str}"

    cur.close()
    conn.close()

    return jsonify(
        success=True,
        message=msg,
        action=action,
        employee={"id": emp["id"], "name": emp["name"], "photo": emp.get("face_photo")},
        confidence=round(score * 100, 1),
        time=time_str,
    )


# ── Attendance Records ────────────────────────────────────────────────


@app.route("/attendance")
@login_required
def attendance():
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    filter_date = request.args.get("date", datetime.now(IST).date().isoformat())
    cur.execute(
        "SELECT a.*, e.name AS employee_name, e.face_photo "
        "FROM attendance a JOIN employees e ON a.employee_id = e.id "
        "WHERE a.date=%s ORDER BY a.id DESC",
        (filter_date,),
    )
    records = cur.fetchall()

    cur.execute("SELECT id, name FROM employees WHERE status='Active' ORDER BY name")
    emp_list = cur.fetchall()

    cur.close()
    conn.close()
    return render_template(
        "attendance.html", records=records, employees=emp_list, filter_date=filter_date,
    )


@app.route("/attendance/mark", methods=["POST"])
@login_required
def mark_attendance():
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO attendance (employee_id, date, check_in, check_out, status, verified_by) "
        "VALUES (%s,%s,%s,%s,%s,'manual')",
        (request.form["employee_id"], request.form["date"],
         request.form.get("check_in") or None, request.form.get("check_out") or None,
         request.form["status"]),
    )
    conn.commit()
    cur.close()
    conn.close()
    flash("Attendance marked manually", "success")
    return redirect(url_for("attendance"))


# ── Reports ───────────────────────────────────────────────────────────


@app.route("/reports")
@login_required
def reports():
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    cur.execute(
        "SELECT e.name, "
        "  COUNT(a.id) AS total_days, "
        "  SUM(a.status='Present') AS present, "
        "  SUM(a.status='Absent') AS absent, "
        "  SUM(a.verified_by='face') AS face_count, "
        "  ROUND(SUM(a.status='Present')/COUNT(a.id)*100, 1) AS percentage "
        "FROM employees e "
        "LEFT JOIN attendance a ON e.id = a.employee_id "
        "GROUP BY e.id, e.name HAVING total_days > 0 ORDER BY e.name"
    )
    report_data = cur.fetchall()

    cur.execute("SELECT COUNT(*) AS c FROM employees")
    total_emp = cur.fetchone()["c"]

    today = datetime.now(IST).date().isoformat()
    cur.execute("SELECT COUNT(*) AS c FROM attendance WHERE date=%s AND status='Present'", (today,))
    present = cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) AS c FROM attendance WHERE date=%s AND verified_by='face'", (today,))
    face_count = cur.fetchone()["c"]

    cur.close()
    conn.close()
    return render_template(
        "reports.html", report_data=report_data,
        total_employees=total_emp, present_today=present, face_today=face_count,
    )


# ── Payroll & Settings ────────────────────────────────────────────────


@app.route("/payroll")
@login_required
def payroll():
    return render_template("payroll.html")


@app.route("/settings")
@login_required
def settings():
    return render_template("settings.html")


# ── Run ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    init_db()
    rebuild_faiss()
    app.run(host="0.0.0.0", port=5000, debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
