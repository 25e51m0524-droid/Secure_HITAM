from flask import Flask, render_template, request, session, redirect, url_for, flash
from flask_mail import Mail, Message
import sqlite3
from datetime import datetime
import secrets
import qrcode
from dotenv import load_dotenv
import os
load_dotenv()


app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")

app.config["MAIL_SERVER"] = os.getenv("MAIL_SERVER")
app.config["MAIL_PORT"] = int(os.getenv("MAIL_PORT", 587))
app.config["MAIL_USE_TLS"] = os.getenv("MAIL_USE_TLS", "True") == "True"
app.config["MAIL_USERNAME"] = os.getenv("MAIL_USERNAME")
app.config["MAIL_PASSWORD"] = os.getenv("MAIL_PASSWORD")
app.config["MAIL_DEFAULT_SENDER"] = os.getenv("MAIL_DEFAULT_SENDER")

mail = Mail(app)

QR_FOLDER = os.path.join("static", "qr")
os.makedirs(QR_FOLDER, exist_ok=True)


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_db():
    conn = sqlite3.connect("college.db")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL,
            full_name TEXT NOT NULL,
            is_verified INTEGER DEFAULT 0,
            verification_token TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS gate_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_name TEXT NOT NULL,
            roll_no TEXT NOT NULL,
            department TEXT NOT NULL,
            reason TEXT NOT NULL,
            out_time TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            mentor_comment TEXT DEFAULT '',
            qr_code TEXT DEFAULT '',
            created_at TEXT NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS visitor_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            visitor_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            purpose TEXT NOT NULL,
            person_to_meet TEXT NOT NULL,
            entry_time TEXT NOT NULL,
            exit_time TEXT DEFAULT '',
            status TEXT DEFAULT 'Inside'
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS emergencies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            emergency_type TEXT NOT NULL,
            location TEXT NOT NULL,
            message TEXT NOT NULL,
            status TEXT DEFAULT 'Active',
            created_at TEXT NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_name TEXT NOT NULL,
            issue_type TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT DEFAULT 'Open',
            created_at TEXT NOT NULL
        )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS hostel_entries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT NOT NULL,
        student_name TEXT NOT NULL,
        hostel_name TEXT NOT NULL,
        entry_type TEXT NOT NULL,
        reason TEXT,
        entry_time TEXT NOT NULL,
        verified_by TEXT NOT NULL
    )
""")

    # Default verified demo accounts.
    # Format: username, email, password, role, full_name, is_verified, verification_token
    default_users = [
        ("student", "student@hitam.org", "student", "Student", "Demo Student", 1, None),
        ("mentor", "mentor@hitam.org", "mentor", "Mentor", "Demo Mentor", 1, None),
        ("guard", "guard@hitam.org", "guard", "Guard", "Security Guard", 1, None),
        ("admin", "admin@hitam.org", "admin", "Admin", "Admin User", 1, None),
        ("23cse001", "23cse001@hitam.org", "hitam123", "Student", "HITAM Student", 1, None),
        ("faculty01", "faculty01@hitam.org", "mentor123", "Mentor", "HITAM Faculty Mentor", 1, None),
        ("security01", "security01@hitam.org", "guard123", "Guard", "HITAM Security Guard", 1, None)
    ]

    for user in default_users:
        c.execute("""
            INSERT OR IGNORE INTO users
            (username, email, password, role, full_name, is_verified, verification_token)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, user)

    conn.commit()
    conn.close()


def send_verification_mail(full_name, email, verification_link):
    msg = Message(
        "Verify your Secure HITAM account",
        recipients=[email]
    )

    msg.body = f"""
Hello {full_name},

Welcome to Secure HITAM.

Click the link below to verify your account:

{verification_link}

After verification, you can login.

Secure HITAM Team
"""

    mail.send(msg)


def email_configured():
    return (
        app.config["MAIL_USERNAME"] != "your_email@gmail.com"
        and app.config["MAIL_PASSWORD"] != "your_gmail_app_password"
    )


def login_required(*allowed_roles):
    def decorator(func):
        def wrapper(*args, **kwargs):
            if "username" not in session:
                return redirect(url_for("login"))

            if allowed_roles and session.get("role") not in allowed_roles:
                flash("You do not have permission to access that page.")
                return redirect(url_for("home"))

            return func(*args, **kwargs)

        wrapper.__name__ = func.__name__
        return wrapper

    return decorator


@app.route("/")
def home():
    if "username" not in session:
        return redirect(url_for("login"))

    role = session.get("role")

    if role == "Student":
        return redirect(url_for("student_dashboard"))

    if role == "Mentor":
        return redirect(url_for("mentor_dashboard"))

    if role in ["Guard", "Admin"]:
        return redirect(url_for("security_dashboard"))

    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        conn = get_db()
        user = conn.execute("""
            SELECT * FROM users
            WHERE username = ? AND password = ?
        """, (username, password)).fetchone()

        if user:
            if user["is_verified"] == 0:
                conn.close()
                flash("Please verify your email before logging in.")
                return redirect(url_for("login"))

            session["username"] = user["username"]
            session["email"] = user["email"]
            session["role"] = user["role"]
            session["full_name"] = user["full_name"]
            conn.close()

            return redirect(url_for("home"))

        conn.close()
        flash("Invalid username or password.")

    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip().lower()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "").strip()
        role = request.form.get("role", "Student").strip()

        if role not in ["Student", "Mentor", "Guard"]:
            role = "Student"

        if not full_name or not username or not email or not password:
            flash("Please fill all fields.")
            return redirect(url_for("register"))

        if not email.endswith("@hitam.org"):
            flash("Only HITAM email IDs ending with @hitam.org are allowed.")
            return redirect(url_for("register"))

        if role == "Student":
            expected_email = f"{username}@hitam.org"
            if email != expected_email:
                flash("For students, email must be in this format: rollno@hitam.org")
                return redirect(url_for("register"))

        token = secrets.token_urlsafe(32)

        conn = get_db()
        try:
            conn.execute("""
                INSERT INTO users
                (username, email, password, role, full_name, is_verified, verification_token)
                VALUES (?, ?, ?, ?, ?, 0, ?)
            """, (username, email, password, role, full_name, token))
            conn.commit()

            verification_link = url_for("verify_email", token=token, _external=True)

            if email_configured():
                send_verification_mail(full_name, email, verification_link)
                flash("Account created. Check your email and verify your account before login.")
            else:
                flash("Account created. Email is not configured, so use the verification link shown below.")
                return render_template("verification_link.html", verification_link=verification_link)

            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            flash("This ID or email already exists.")
        finally:
            conn.close()

    return render_template("register.html")


@app.route("/verify/<token>")
def verify_email(token):
    conn = get_db()

    user = conn.execute("""
        SELECT * FROM users
        WHERE verification_token = ?
    """, (token,)).fetchone()

    if not user:
        conn.close()
        flash("Invalid or expired verification link.")
        return redirect(url_for("login"))

    conn.execute("""
        UPDATE users
        SET is_verified = 1, verification_token = NULL
        WHERE verification_token = ?
    """, (token,))

    conn.commit()
    conn.close()

    flash("Email verified successfully. You can now login.")
    return redirect(url_for("login"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/student/dashboard")
@login_required("Student")
def student_dashboard():
    conn = get_db()

    gate_requests = conn.execute("""
        SELECT * FROM gate_requests
        WHERE student_name = ?
        ORDER BY id DESC
    """, (session["full_name"],)).fetchall()

    complaints = conn.execute("""
        SELECT * FROM complaints
        WHERE student_name = ?
        ORDER BY id DESC
    """, (session["full_name"],)).fetchall()

    active_emergencies = conn.execute("""
        SELECT * FROM emergencies
        WHERE status = 'Active'
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "student_dashboard.html",
        gate_requests=gate_requests,
        complaints=complaints,
        active_emergencies=active_emergencies
    )


@app.route("/student/gate-pass", methods=["POST"])
@login_required("Student")
def create_gate_pass():
    roll_no = request.form["roll_no"]
    department = request.form["department"]
    reason = request.form["reason"]
    out_time = request.form["out_time"]

    conn = get_db()
    conn.execute("""
        INSERT INTO gate_requests(student_name, roll_no, department, reason, out_time, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (session["full_name"], roll_no, department, reason, out_time, now()))

    conn.commit()
    conn.close()

    flash("Gate pass request sent to mentor.")
    return redirect(url_for("student_dashboard"))


@app.route("/student/complaint", methods=["POST"])
@login_required("Student")
def create_complaint():
    description = request.form["description"]

    conn = get_db()
    conn.execute("""
        INSERT INTO complaints(student_name, issue_type, description, created_at)
        VALUES (?, ?, ?, ?)
    """, (session["full_name"], "General", description, now()))

    conn.commit()
    conn.close()

    flash("Problem report submitted.")
    return redirect(url_for("student_dashboard"))


@app.route("/mentor/dashboard")
@login_required("Mentor", "Admin")
def mentor_dashboard():
    conn = get_db()

    pending_requests = conn.execute("""
        SELECT * FROM gate_requests
        WHERE status = 'Pending'
        ORDER BY id DESC
    """).fetchall()

    decided_requests = conn.execute("""
        SELECT * FROM gate_requests
        WHERE status != 'Pending'
        ORDER BY id DESC
        LIMIT 10
    """).fetchall()

    conn.close()

    return render_template(
        "teacher_dashboard.html",
        pending_requests=pending_requests,
        decided_requests=decided_requests
    )


@app.route("/mentor/gate-pass/<int:request_id>/<decision>", methods=["POST"])
@login_required("Mentor", "Admin")
def decide_gate_pass(request_id, decision):
    comment = request.form.get("comment", "").strip()
    status = "Approved" if decision == "approve" else "Rejected"

    conn = get_db()
    qr_code_path = ""

    if status == "Approved":
        qr_data = url_for("verify_gate_pass", request_id=request_id, _external=True)
        qr_filename = f"gatepass_{request_id}.png"
        qr_full_path = os.path.join(QR_FOLDER, qr_filename)

        img = qrcode.make(qr_data)
        img.save(qr_full_path)

        qr_code_path = f"qr/{qr_filename}"

    conn.execute("""
        UPDATE gate_requests
        SET status = ?, mentor_comment = ?, qr_code = ?
        WHERE id = ?
    """, (status, comment, qr_code_path, request_id))

    conn.commit()
    conn.close()

    flash(f"Gate pass request {status.lower()}.")
    return redirect(url_for("mentor_dashboard"))


@app.route("/verify-gate-pass/<int:request_id>")
def verify_gate_pass(request_id):
    conn = get_db()
    gate_pass = conn.execute("""
        SELECT * FROM gate_requests
        WHERE id = ?
    """, (request_id,)).fetchone()
    conn.close()

    if not gate_pass:
        return render_template("qr_verify.html", valid=False, gate_pass=None)

    return render_template("qr_verify.html", valid=True, gate_pass=gate_pass)


@app.route("/security/dashboard")
@login_required("Guard", "Admin")
def security_dashboard():
    conn = get_db()

    approved_passes = conn.execute("""
        SELECT * FROM gate_requests
        WHERE status = 'Approved'
        ORDER BY id DESC
        LIMIT 10
    """).fetchall()

    visitors = conn.execute("""
        SELECT * FROM visitor_logs
        ORDER BY id DESC
        LIMIT 10
    """).fetchall()

    emergencies = conn.execute("""
        SELECT * FROM emergencies
        ORDER BY id DESC
        LIMIT 10
    """).fetchall()

    complaints = conn.execute("""
        SELECT * FROM complaints
        ORDER BY id DESC
        LIMIT 10
    """).fetchall()

    hostel_entries = conn.execute("""
    SELECT * FROM hostel_entries
    ORDER BY id DESC
    LIMIT 15
""").fetchall()

    conn.close()

    return render_template(
        "security_dashboard.html",
        approved_passes=approved_passes,
        visitors=visitors,
        emergencies=emergencies,
        complaints=complaints,
        hostel_entries=hostel_entries
    )


@app.route("/security/visitor-entry", methods=["POST"])
@login_required("Guard", "Admin")
def visitor_entry():
    visitor_name = request.form["visitor_name"]
    phone = request.form["phone"]
    purpose = request.form["purpose"]
    person_to_meet = request.form["person_to_meet"]

    conn = get_db()
    conn.execute("""
        INSERT INTO visitor_logs(visitor_name, phone, purpose, person_to_meet, entry_time)
        VALUES (?, ?, ?, ?, ?)
    """, (visitor_name, phone, purpose, person_to_meet, now()))

    conn.commit()
    conn.close()

    flash("Visitor entry recorded.")
    return redirect(url_for("security_dashboard"))


@app.route("/security/visitor-exit/<int:visitor_id>", methods=["POST"])
@login_required("Guard", "Admin")
def visitor_exit(visitor_id):
    conn = get_db()
    conn.execute("""
        UPDATE visitor_logs
        SET exit_time = ?, status = 'Exited'
        WHERE id = ?
    """, (now(), visitor_id))

    conn.commit()
    conn.close()

    flash("Visitor exit updated.")
    return redirect(url_for("security_dashboard"))


@app.route("/security/emergency", methods=["POST"])
@login_required("Guard", "Admin")
def emergency_alert():
    emergency_type = request.form["emergency_type"]
    location = request.form["location"]
    message = request.form["message"]

    conn = get_db()
    conn.execute("""
        INSERT INTO emergencies(emergency_type, location, message, created_at)
        VALUES (?, ?, ?, ?)
    """, (emergency_type, location, message, now()))

    conn.commit()
    conn.close()

    flash("Emergency alert created.")
    return redirect(url_for("security_dashboard"))


@app.route("/security/emergency/resolve/<int:emergency_id>", methods=["POST"])
@login_required("Guard", "Admin")
def resolve_emergency(emergency_id):
    conn = get_db()
    conn.execute("""
        UPDATE emergencies
        SET status = 'Resolved'
        WHERE id = ?
    """, (emergency_id,))

    conn.commit()
    conn.close()

    flash("Emergency marked as resolved.")
    return redirect(url_for("security_dashboard"))


@app.route("/security/complaint/close/<int:complaint_id>", methods=["POST"])
@login_required("Guard", "Admin")
def close_complaint(complaint_id):
    conn = get_db()
    conn.execute("""
        UPDATE complaints
        SET status = 'Closed'
        WHERE id = ?
    """, (complaint_id,))

    conn.commit()
    conn.close()

    flash("Complaint closed.")
    return redirect(url_for("security_dashboard"))


@app.route("/security/admin/delete-user", methods=["POST"])
@login_required("Admin")
def delete_user_id():
    username = request.form.get("delete_username", "").strip().lower()

    if not username:
        flash("Please enter a valid user ID.")
        return redirect(url_for("security_dashboard"))

    if username == session.get("username"):
        flash("You cannot delete your own admin account while logged in.")
        return redirect(url_for("security_dashboard"))

    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()

    if not user:
        conn.close()
        flash("User ID not found.")
        return redirect(url_for("security_dashboard"))

    if user["username"] == "admin":
        conn.close()
        flash("The main admin account cannot be deleted.")
        return redirect(url_for("security_dashboard"))

    conn.execute("DELETE FROM users WHERE username = ?", (username,))
    conn.commit()
    conn.close()

    flash(f"User ID '{username}' has been deleted.")
    return redirect(url_for("security_dashboard"))

@app.route("/security/hostel-entry", methods=["POST"])
@login_required("Guard", "Admin")
def hostel_entry():
    student_id = request.form["student_id"].strip().lower()
    hostel_name = request.form["hostel_name"]
    entry_type = request.form["entry_type"]
    reason = request.form.get("reason", "")

    conn = get_db()

    student = conn.execute("""
        SELECT * FROM users
        WHERE username = ?
        AND role = 'Student'
        AND is_verified = 1
    """, (student_id,)).fetchone()

    if not student:
        conn.close()
        flash("Invalid student ID. Only verified student IDs are allowed.")
        return redirect(url_for("security_dashboard"))
    
    entry_time = request.form["entry_time"]
    
    conn.execute("""
        INSERT INTO hostel_entries
        (student_id, student_name, hostel_name, entry_type, reason, entry_time, verified_by)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        student["username"],
        student["full_name"],
        hostel_name,
        entry_type,
        reason,
        entry_time,
        session["full_name"]
    ))

    conn.commit()
    conn.close()

    flash("Hostel entry recorded successfully.")
    return redirect(url_for("security_dashboard"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="0.0.0.0", port=4040)
    