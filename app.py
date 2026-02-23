from flask import Flask, render_template, request, redirect
import sqlite3
from datetime import datetime
import csv
from io import StringIO

app = Flask(__name__)

# Simple in-memory admin/parent user store so passwords can be reset
ADMIN_USERS = {
    "alok": "alok123",
    "priya": "priya123",
    "kala": "kala123",
    "admin": "admin123"
}

PARENT_USERS = {
    "parent": "parent123",
    "parent1": "pass123",
    "parent2": "pass123"
}

# Simple recovery code used for admin/parent forgot flow (replace in production)
RECOVERY_CODE = "recovery2026"

# Subject names mapping for display
SUBJECTS = {
    "m1": "Programming Fundamentals",
    "m2": "Data Structures",
    "m3": "Database Management",
    "m4": "Web Development",
    "m5": "Software Engineering"
}

BRANCHES = {
    "CSE": "Computer Science & Engineering",
    "ECE": "Electronics & Communication Engineering",
    "ME": "Mechanical Engineering",
    "CE": "Civil Engineering",
    "EE": "Electrical Engineering"
}

# ---------------- DATABASE SETUP ----------------
def init_db():
    conn = sqlite3.connect("students.db")
    
    # Create students table (use registration number and semester)
    conn.execute("""
    CREATE TABLE IF NOT EXISTS students(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        reg TEXT UNIQUE NOT NULL,
        branch TEXT NOT NULL DEFAULT 'CSE',
        semester INTEGER,
        m1 INTEGER,
        m2 INTEGER,
        m3 INTEGER,
        m4 INTEGER,
        m5 INTEGER,
        practical_marks INTEGER DEFAULT 0,
        total INTEGER,
        avg REAL,
        grade TEXT,
        fee REAL DEFAULT 0
    )
    """)
    
    # Create attendance table (reference registration number)
    conn.execute("""
    CREATE TABLE IF NOT EXISTS attendance(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        reg TEXT NOT NULL,
        date TEXT NOT NULL,
        status TEXT NOT NULL,
        FOREIGN KEY(reg) REFERENCES students(reg)
    )
    """)
    
    conn.commit()
    conn.close()
    # Ensure password column exists (migration for older DBs)
    try:
        conn = sqlite3.connect("students.db")
        cur = conn.cursor()
        cur.execute("PRAGMA table_info(students)")
        cols = [r[1] for r in cur.fetchall()]
        if 'password' not in cols:
            cur.execute("ALTER TABLE students ADD COLUMN password TEXT")
            conn.commit()
        conn.close()
    except Exception:
        pass

def add_sample_data():
    """Add B.Tech sample student data"""
    conn = sqlite3.connect("students.db")
    cur = conn.cursor()
    
    try:
        # Check if data already exists
        cur.execute("SELECT COUNT(*) FROM students")
        if cur.fetchone()[0] > 0:
            conn.close()
            return
    except Exception as e:
        print(f"Error checking students table: {e}")
        conn.close()
        return
    
    # B.Tech sample data with branches
    students = [
        ("Rajesh Kumar", "2401001", "CSE", 3, 85, 90, 78, 88, 92, 45, 15000),
        ("Priya Sharma", "2401002", "ECE", 3, 92, 88, 95, 90, 87, 48, 15000),
        ("Amit Singh", "2401003", "ME", 3, 75, 80, 72, 78, 85, 40, 15000),
        ("Neha Gupta", "2401004", "CE", 3, 88, 91, 89, 92, 90, 47, 15000),
        ("Vikram Patel", "2401005", "EE", 3, 70, 75, 68, 72, 76, 38, 15000),
        ("Ananya Verma", "2401006", "CSE", 3, 95, 93, 97, 94, 96, 49, 15000),
        ("Rohan Joshi", "2401007", "ECE", 3, 82, 85, 80, 83, 81, 44, 15000),
        ("Divya Nair", "2401008", "ME", 3, 89, 87, 91, 88, 86, 46, 15000),
        ("Arjun Desai", "2401009", "CE", 3, 78, 81, 76, 79, 82, 42, 15000),
        ("Pooja Bhat", "2401010", "EE", 3, 91, 89, 93, 90, 92, 48, 15000),
    ]
    
    for name, reg, branch, semester, m1, m2, m3, m4, m5, practical_marks, fee in students:
        total = m1 + m2 + m3 + m4 + m5
        avg = total / 5
        
        if avg >= 75:
            grade = "A"
        elif avg >= 60:
            grade = "B"
        elif avg >= 40:
            grade = "C"
        else:
            grade = "Fail"
        
        try:
            cur.execute("""
                INSERT INTO students 
                (name, reg, branch, semester, m1, m2, m3, m4, m5, practical_marks, total, avg, grade, fee)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (name, reg, branch, semester, m1, m2, m3, m4, m5, practical_marks, total, avg, grade, fee))
        except Exception as e:
            print(f"Error inserting student {name}: {e}")
    
    conn.commit()
    # Ensure default password for sample students (simple default)
    try:
        cur.execute("UPDATE students SET password = 'student123' WHERE password IS NULL")
        conn.commit()
    except Exception:
        pass
    conn.close()

def add_sample_attendance():
    """Add sample attendance data"""
    conn = sqlite3.connect("students.db")
    cur = conn.cursor()
    
    try:
        # Check if attendance data exists
        cur.execute("SELECT COUNT(*) FROM attendance")
        if cur.fetchone()[0] > 0:
            conn.close()
            return
    except Exception as e:
        print(f"Error checking attendance table: {e}")
        conn.close()
        return
    
    regs = ["2401001", "2401002", "2401003", "2401004", "2401005", "2401006", "2401007", "2401008", "2401009", "2401010"]
    dates = ["2026-02-15", "2026-02-16", "2026-02-17", "2026-02-18", "2026-02-19", "2026-02-20", "2026-02-21"]
    
    for reg in regs:
        for i, date in enumerate(dates):
            status = "Present" if i % 2 == 0 else "Present" if i % 3 == 0 else "Absent"
            try:
                cur.execute("""
                    INSERT INTO attendance (reg, date, status)
                    VALUES (?, ?, ?)
                """, (reg, date, status))
            except Exception as e:
                print(f"Error inserting attendance for {reg}: {e}")
    
    conn.commit()
    conn.close()

# Initialize database
try:
    init_db()
    add_sample_data()
    add_sample_attendance()
    print("✓ Database initialized successfully")
except Exception as e:
    print(f"Error initializing database: {e}")

# ---------------- LOGIN ----------------
@app.route("/", methods=["GET", "POST"])
def login():
    error_message = None
    
    if request.method == "POST":
        login_type = request.form.get("login_type", "admin")
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        reg = request.form.get("reg", "")

        # Admin Login
        if login_type == "admin":
            if username in ADMIN_USERS and ADMIN_USERS[username] == password:
                return redirect("/admin")
            else:
                error_message = "Invalid Admin credentials"

        # Student Login
        elif login_type == "student":
            # Verify student by registration number and per-student password
            conn = sqlite3.connect("students.db")
            cur = conn.cursor()
            cur.execute("SELECT password FROM students WHERE reg=?", (reg,))
            row = cur.fetchone()
            conn.close()

            stored = row[0] if row else None
            # If no stored password, fall back to default 'student123'
            if stored is None:
                stored = 'student123'

            if stored and password == stored:
                return redirect(f"/student?reg={reg}")
            else:
                error_message = "Invalid Student Registration or Password"

        # Parent Login
        elif login_type == "parent":
            if username in PARENT_USERS and PARENT_USERS[username] == password:
                return redirect("/parent")
            else:
                error_message = "Invalid Parent credentials"

    return render_template("login.html", error_message=error_message)

# ---------------- ADMIN PAGE ----------------
@app.route("/admin")
def admin():
    conn = sqlite3.connect("students.db")
    cur = conn.cursor()
    cur.execute("SELECT * FROM students ORDER BY reg")
    all_students = cur.fetchall()
    conn.close()
    return render_template("admin.html", students=all_students, subjects=SUBJECTS, branches=BRANCHES)


@app.route('/reset_password', methods=['POST'])
def reset_password():
    try:
        login_type = request.form.get('login_type', 'student')
        newpw = request.form.get('new_password', 'student123')
        if login_type == 'student':
            reg = request.form['reg']
            conn = sqlite3.connect('students.db')
            cur = conn.cursor()
            cur.execute('UPDATE students SET password=? WHERE reg=?', (newpw, reg))
            conn.commit()
            conn.close()
            return ("OK", 200)
        elif login_type == 'admin':
            username = request.form['username']
            if username in ADMIN_USERS:
                ADMIN_USERS[username] = newpw
                return ("OK", 200)
            else:
                return ("User not found", 404)
        elif login_type == 'parent':
            username = request.form['username']
            if username in PARENT_USERS:
                PARENT_USERS[username] = newpw
                return ("OK", 200)
            else:
                return ("Parent not found", 404)
    except Exception as e:
        return (str(e), 500)


@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    message = None
    if request.method == 'POST':
        login_type = request.form.get('login_type', 'student')
        newpw = request.form.get('new_password')
        try:
            if login_type == 'student':
                reg = request.form.get('reg')
                fee = request.form.get('fee')
                conn = sqlite3.connect('students.db')
                cur = conn.cursor()
                cur.execute('SELECT fee FROM students WHERE reg=?', (reg,))
                row = cur.fetchone()
                if not row:
                    message = 'Registration not found'
                else:
                    stored_fee = str(row[0]) if row[0] is not None else ''
                    # Simple verification: student provides fee amount
                    if fee and fee == stored_fee:
                        cur.execute('UPDATE students SET password=? WHERE reg=?', (newpw, reg))
                        conn.commit()
                        message = 'Password updated. Please login.'
                    else:
                        message = 'Verification failed. Provide matching fee amount.'
                conn.close()
            elif login_type in ('admin', 'parent'):
                username = request.form.get('username')
                recovery = request.form.get('recovery_code')
                if recovery != RECOVERY_CODE:
                    message = 'Invalid recovery code.'
                else:
                    if login_type == 'admin':
                        if username in ADMIN_USERS:
                            ADMIN_USERS[username] = newpw
                            message = 'Admin password updated. Please login.'
                        else:
                            message = 'Admin username not found.'
                    else:
                        if username in PARENT_USERS:
                            PARENT_USERS[username] = newpw
                            message = 'Parent password updated. Please login.'
                        else:
                            message = 'Parent username not found.'
        except Exception as e:
            message = f'Error: {e}'
    return render_template('forgot_password.html', message=message)


@app.route('/student_change_password', methods=['GET', 'POST'])
def student_change_password():
    message = None
    reg = request.args.get('reg') or request.form.get('reg')
    if request.method == 'POST':
        reg = request.form.get('reg')
        current = request.form.get('current_password')
        newpw = request.form.get('new_password')
        try:
            conn = sqlite3.connect('students.db')
            cur = conn.cursor()
            cur.execute('SELECT password FROM students WHERE reg=?', (reg,))
            row = cur.fetchone()
            conn.close()
            stored = row[0] if row else None
            if stored is None:
                stored = 'student123'
            if current == stored:
                conn = sqlite3.connect('students.db')
                cur = conn.cursor()
                cur.execute('UPDATE students SET password=? WHERE reg=?', (newpw, reg))
                conn.commit()
                conn.close()
                message = 'Password changed successfully.'
            else:
                message = 'Current password incorrect.'
        except Exception as e:
            message = f'Error: {e}'
    return render_template('student_change_password.html', reg=reg, message=message)

# ---------------- ADD STUDENT ----------------
@app.route("/add", methods=["POST"])
def add_student():
    try:
        name = request.form["name"]
        reg = request.form["reg"]
        branch = request.form.get("branch", "CSE")
        semester = int(request.form.get("semester", 1))
        m1 = int(request.form["m1"])
        m2 = int(request.form["m2"])
        m3 = int(request.form["m3"])
        m4 = int(request.form["m4"])
        m5 = int(request.form["m5"])
        practical_marks = int(request.form.get("practical_marks", 0))
        fee = float(request.form.get("fee", 0))

        total = m1 + m2 + m3 + m4 + m5
        avg = total / 5

        if avg >= 75:
            grade = "A"
        elif avg >= 60:
            grade = "B"
        elif avg >= 40:
            grade = "C"
        else:
            grade = "Fail"

        conn = sqlite3.connect("students.db")
        conn.execute("""
            INSERT INTO students 
            (name, reg, branch, semester, m1, m2, m3, m4, m5, practical_marks, total, avg, grade, fee)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (name, reg, branch, semester, m1, m2, m3, m4, m5, practical_marks, total, avg, grade, fee))
        conn.commit()
        conn.close()

        # Redirect back to admin with all students
        return redirect("/admin?success=1")

    except Exception as e:
        return f"Error: {str(e)}"

# ---------------- STUDENT RESULT ----------------
@app.route("/student", methods=["GET", "POST"])
def student():
    data = None
    attendance = None
    reg = None

    if request.method == "POST":
        reg = request.form.get("reg", "")
    else:
        # Check if reg is passed as URL parameter (from logged in student)
        reg = request.args.get("reg", "")

    if reg:
        conn = sqlite3.connect("students.db")
        cur = conn.cursor()
        cur.execute("SELECT * FROM students WHERE reg=?", (reg,))
        data = cur.fetchone()
        
        # Get attendance for this student (using registration number from data)
        if data:
            cur.execute("SELECT * FROM attendance WHERE reg=? ORDER BY date DESC", (data[2],))
            attendance = cur.fetchall()
        conn.close()

    return render_template("student.html", data=data, attendance=attendance, reg=reg, subjects=SUBJECTS, branches=BRANCHES)

# ---------------- PARENT PAGE ----------------
@app.route("/parent")
def parent_page():
    conn = sqlite3.connect("students.db")
    cur = conn.cursor()
    cur.execute("SELECT * FROM students ORDER BY reg")
    all_students = cur.fetchall()
    conn.close()
    return render_template("parent.html", students=all_students, subjects=SUBJECTS, branches=BRANCHES)

# ---------------- VIEW STUDENT DETAILS (PARENT) ----------------
@app.route("/view_student/<reg>") 
def view_student(reg):
    conn = sqlite3.connect("students.db")
    cur = conn.cursor()
    cur.execute("SELECT * FROM students WHERE reg=?", (reg,))
    student = cur.fetchone()
    cur.execute("SELECT * FROM attendance WHERE reg=? ORDER BY date DESC", (reg,))
    attendance = cur.fetchall()
    
    # Calculate attendance percentage
    if attendance:
        present = sum(1 for att in attendance if att[3] == "Present")
        total = len(attendance)
        percentage = (present / total * 100) if total > 0 else 0
    else:
        percentage = 0
    
    conn.close()
    return render_template("attendance_view.html", student=student, attendance=attendance, percentage=percentage)

# ---------------- ATTENDANCE MANAGEMENT (ADMIN) ----------------
@app.route("/attendance")
def attendance_page():
    conn = sqlite3.connect("students.db")
    cur = conn.cursor()
    cur.execute("SELECT * FROM students")
    students = cur.fetchall()
    conn.close()
    return render_template("attendance.html", students=students, subjects=SUBJECTS, branches=BRANCHES)

# ---------------- GET ATTENDANCE FOR ADMIN ----------------
@app.route("/get_attendance/<reg>")
def get_attendance(reg):
    conn = sqlite3.connect("students.db")
    cur = conn.cursor()
    cur.execute("SELECT * FROM students WHERE reg=?", (reg,))
    student = cur.fetchone()
    cur.execute("SELECT * FROM attendance WHERE reg=? ORDER BY date DESC", (reg,))
    attendance = cur.fetchall()
    
    # Calculate attendance percentage
    if attendance:
        present = sum(1 for att in attendance if att[3] == "Present")
        total = len(attendance)
        percentage = (present / total * 100) if total > 0 else 0
    else:
        percentage = 0
    
    conn.close()
    return render_template("attendance_view.html", student=student, attendance=attendance, percentage=percentage)

# ---------------- ADD ATTENDANCE (ADMIN) ----------------
@app.route("/add_attendance", methods=["POST"])
def add_attendance():
    try:
        reg = request.form["reg"]
        date = request.form["date"]
        status = request.form["status"]
        # Upsert: remove existing record for reg+date then insert
        conn = sqlite3.connect("students.db")
        cur = conn.cursor()
        cur.execute("DELETE FROM attendance WHERE reg=? AND date=?", (reg, date))
        cur.execute("INSERT INTO attendance (reg, date, status) VALUES (?, ?, ?)", (reg, date, status))
        conn.commit()
        conn.close()

        # If request is AJAX (fetch) return simple OK, else redirect
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return ("OK", 200)
        return redirect("/attendance?success=1")
    except Exception as e:
        return f"Error: {str(e)}"

# -------- GET ATTENDANCE BY DATE (AJAX fragment) --------
@app.route("/attendance_by_date")
def attendance_by_date():
    date = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
    branch = request.args.get('branch', '')
    semester = request.args.get('semester', '')

    conn = sqlite3.connect("students.db")
    cur = conn.cursor()

    query = "SELECT s.reg, s.name, s.branch, s.semester, COALESCE(a.status, 'Absent') as status FROM students s LEFT JOIN attendance a ON s.reg = a.reg AND a.date = ? WHERE 1=1"
    params = [date]
    if branch:
        query += " AND s.branch=?"
        params.append(branch)
    if semester:
        query += " AND s.semester=?"
        params.append(int(semester))
    query += " ORDER BY s.reg"

    cur.execute(query, params)
    rows = cur.fetchall()
    conn.close()

    return render_template('attendance_daily_fragment.html', rows=rows, date=date)


@app.route('/edit_attendance', methods=['POST'])
def edit_attendance():
    try:
        reg = request.form['reg']
        date = request.form['date']
        status = request.form['status']
        conn = sqlite3.connect('students.db')
        cur = conn.cursor()
        # update if exists else insert
        cur.execute("SELECT id FROM attendance WHERE reg=? AND date=?", (reg, date))
        r = cur.fetchone()
        if r:
            cur.execute("UPDATE attendance SET status=? WHERE id=?", (status, r[0]))
        else:
            cur.execute("INSERT INTO attendance (reg, date, status) VALUES (?, ?, ?)", (reg, date, status))
        conn.commit()
        conn.close()
        return ("OK", 200)
    except Exception as e:
        return (str(e), 500)


@app.route('/delete_attendance', methods=['POST'])
def delete_attendance():
    try:
        reg = request.form['reg']
        date = request.form['date']
        conn = sqlite3.connect('students.db')
        cur = conn.cursor()
        cur.execute('DELETE FROM attendance WHERE reg=? AND date=?', (reg, date))
        conn.commit()
        conn.close()
        return ("OK", 200)
    except Exception as e:
        return (str(e), 500)

# -------- BULK ATTENDANCE MARKING --------
@app.route("/bulk_attendance", methods=["POST"])
def bulk_attendance():
    try:
        date = request.form.get("date", datetime.now().strftime("%Y-%m-%d"))
        status = request.form.get("status", "Present")
        branch = request.form.get("branch", "")
        semester = request.form.get("semester", "")
        
        conn = sqlite3.connect("students.db")
        cur = conn.cursor()
        
        # Get students based on filters
        query = "SELECT reg FROM students WHERE 1=1"
        params = []
        
        if branch:
            query += " AND branch=?"
            params.append(branch)
        if semester:
            query += " AND semester=?"
            params.append(int(semester))
        
        cur.execute(query, params)
        regs = [row[0] for row in cur.fetchall()]
        
        # Delete existing attendance for this date
        cur.execute("DELETE FROM attendance WHERE date=? AND reg IN ({})".format(','.join('?' * len(regs))), 
                    [date] + regs)
        
        # Insert new attendance records
        for reg in regs:
            cur.execute("""
                INSERT INTO attendance (reg, date, status)
                VALUES (?, ?, ?)
            """, (reg, date, status))
        
        conn.commit()
        conn.close()
        
        return redirect(f"/attendance?success=1&date={date}")
    except Exception as e:
        return f"Error: {str(e)}"

# -------- ATTENDANCE STATS --------
@app.route("/attendance_stats")
def attendance_stats():
    conn = sqlite3.connect("students.db")
    cur = conn.cursor()
    
    # Get all unique dates with attendance counts
    cur.execute("""
        SELECT date, status, COUNT(*) 
        FROM attendance 
        GROUP BY date, status 
        ORDER BY date DESC
    """)
    stats = cur.fetchall()
    
    # Get student-wise attendance percentage
    cur.execute("""
        SELECT s.reg, s.name, s.branch,
               COUNT(CASE WHEN a.status='Present' THEN 1 END) as present_count,
               COUNT(a.id) as total_count,
               ROUND(COUNT(CASE WHEN a.status='Present' THEN 1 END) * 100.0 / COUNT(a.id), 2) as percentage
        FROM students s
        LEFT JOIN attendance a ON s.reg = a.reg
        GROUP BY s.reg
        ORDER BY percentage DESC
    """)
    student_stats = cur.fetchall()
    
    conn.close()
    return render_template("attendance_stats.html", stats=stats, student_stats=student_stats, branches=BRANCHES)

# -------- EXPORT ATTENDANCE CSV --------
@app.route("/export_attendance")
def export_attendance():
    import csv
    from io import StringIO
    
    try:
        branch = request.args.get("branch", "")
        date = request.args.get("date", "")
        
        conn = sqlite3.connect("students.db")
        cur = conn.cursor()
        
        # Build query
        query = """
            SELECT s.reg, s.name, s.branch, s.semester, a.date, a.status
            FROM students s
            LEFT JOIN attendance a ON s.reg = a.reg
            WHERE 1=1
        """
        params = []
        
        if branch:
            query += " AND s.branch=?"
            params.append(branch)
        if date:
            query += " AND a.date=?"
            params.append(date)
        
        query += " ORDER BY s.reg, a.date"
        cur.execute(query, params)
        rows = cur.fetchall()
        conn.close()
        
        # Create CSV
        output = StringIO()
        writer = csv.writer(output)
        writer.writerow(["Registration", "Name", "Branch", "Semester", "Date", "Status"])
        for row in rows:
            writer.writerow(row)
        
        return output.getvalue(), 200, {
            'Content-Disposition': 'attachment; filename=attendance.csv',
            'Content-Type': 'text/csv'
        }
    except Exception as e:
        return f"Error: {str(e)}"

# -------- ATTENDANCE REPORT BY DATE --------
@app.route("/attendance_report")
def attendance_report():
    try:
        date = request.args.get("date", datetime.now().strftime("%Y-%m-%d"))
        branch = request.args.get("branch", "")
        semester = request.args.get("semester", "")
        
        conn = sqlite3.connect("students.db")
        cur = conn.cursor()
        
        query = """
            SELECT s.reg, s.name, s.branch, s.semester, COALESCE(a.status, 'Absent') as status
            FROM students s
            LEFT JOIN attendance a ON s.reg = a.reg AND a.date=?
            WHERE 1=1
        """
        params = [date]
        
        if branch:
            query += " AND s.branch=?"
            params.append(branch)
        if semester:
            query += " AND s.semester=?"
            params.append(int(semester))
        
        query += " ORDER BY s.reg"
        cur.execute(query, params)
        report_data = cur.fetchall()
        
        # Get summary
        present_count = sum(1 for row in report_data if row[4] == 'Present')
        absent_count = sum(1 for row in report_data if row[4] == 'Absent')
        
        conn.close()
        return render_template("attendance_report.html", 
                             data=report_data, 
                             date=date, 
                             present_count=present_count,
                             absent_count=absent_count,
                             total_count=len(report_data),
                             branches=BRANCHES)
    except Exception as e:
        return f"Error: {str(e)}"

# -------- GET ATTENDANCE HISTORY CALENDAR --------
@app.route("/attendance_calendar/<reg>")
def attendance_calendar(reg):
    try:
        conn = sqlite3.connect("students.db")
        cur = conn.cursor()
        
        # Get all attendance records for this student
        cur.execute("""
            SELECT date, status FROM attendance 
            WHERE reg=? 
            ORDER BY date DESC
            LIMIT 100
        """, (reg,))
        attendance_records = cur.fetchall()
        
        # Get student info
        cur.execute("SELECT name, branch from students WHERE reg=?", (reg,))
        student = cur.fetchone()
        
        conn.close()
        
        return render_template("attendance_calendar.html", 
                             reg=reg, 
                             student_name=student[0] if student else "",
                             student_branch=student[1] if student else "",
                             attendance_records=attendance_records)
    except Exception as e:
        return f"Error: {str(e)}"

# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)

