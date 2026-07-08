# pyrefly: ignore [missing-import]
from flask import Flask, render_template, request, redirect, session, flash, url_for
import sqlite3
from datetime import datetime, timedelta
import csv
from io import StringIO
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
from modules.db import SUBJECTS, CURRICULUM

from flask_seasurf import SeaSurf


app = Flask(__name__)
csrf = SeaSurf(app)

# Persistent secret key for production (fallback to urandom for dev)
app.secret_key = os.environ.get('SECRET_KEY', 'dev_key_persistence_12345')
app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static', 'uploads')
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'materials'), exist_ok=True)
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'assignments'), exist_ok=True)
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'profile_photos'), exist_ok=True)


def get_db_connection():
    conn = sqlite3.connect("students.db")
    conn.row_factory = sqlite3.Row
    return conn

# Removed in-memory dictionaries for ADMIN_USERS and PARENT_USERS
# (They will now be stored in the database)

# Simple recovery code used for admin/parent forgot flow (replace in production)
RECOVERY_CODE = "recovery2026"

# Subject names mapping for display is now imported from modules.db

BRANCHES = {
    "CSE": "Computer Science & Engineering",
    "ECE": "Electronics & Communication Engineering",
    "ME": "Mechanical Engineering",
    "CE": "Civil Engineering",
    "EE": "Electrical Engineering"
}

# ---------------- DATABASE SETUP ----------------
def migrate_db():
    """Ensure database schema is up-to-date by adding missing columns"""
    conn = sqlite3.connect("students.db")
    cur = conn.cursor()
    
    # Define tables and their expected columns
    migrations = {
        "students": ["password", "email", "phone", "address", "profile_photo", "exam_fee", "practical_marks", "branch", "semester", "login_attempts", "is_locked"],
        "attendance": ["class_id", "subject", "session_id"],
        "timetable": ["faculty_id"],
        "teachers": ["email", "phone", "address", "department", "bio", "profile_photo", "login_attempts", "is_locked"],
        "admins": ["name", "email", "phone", "address", "profile_photo", "login_attempts", "is_locked"],
        "parents": ["login_attempts", "is_locked"],
        "online_classes": ["subject"]
    }
    
    for table, columns in migrations.items():
        try:
            cur.execute(f"PRAGMA table_info({table})")
            existing_cols = [row[1] for row in cur.fetchall()]
            
            for col in columns:
                if col not in existing_cols:
                    # Determine column type
                    if col in ["semester", "class_id", "practical_marks", "login_attempts", "is_locked"]:
                        col_type = "INTEGER"
                    elif col == "exam_fee":
                        col_type = "REAL"
                    else:
                        col_type = "TEXT"
                    cur.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_type} DEFAULT 0")
                    print(f"Added column {col} to {table}")
        except Exception as e:
            print(f"Error migrating {table}: {e}")
            
    conn.commit()
    conn.close()

def init_db():
    conn = sqlite3.connect("students.db")
    
    # Create students table
    conn.execute("""
    CREATE TABLE IF NOT EXISTS students(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        reg TEXT UNIQUE NOT NULL,
        branch TEXT NOT NULL DEFAULT 'CSE',
        semester INTEGER,
        password TEXT,
        email TEXT,
        phone TEXT,
        address TEXT,
        m1 INTEGER,
        m2 INTEGER,
        m3 INTEGER,
        m4 INTEGER,
        m5 INTEGER,
        practical_marks INTEGER DEFAULT 0,
        total INTEGER,
        avg REAL,
        grade TEXT,
        fee REAL DEFAULT 0,
        exam_fee REAL DEFAULT 0,
        profile_photo TEXT
    )
    """)
    
    # Create attendance table 
    conn.execute("""
    CREATE TABLE IF NOT EXISTS attendance(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        reg TEXT NOT NULL,
        date TEXT NOT NULL,
        status TEXT NOT NULL,
        class_id INTEGER,
        subject TEXT,
        session_id TEXT,
        FOREIGN KEY(reg) REFERENCES students(reg)
    )
    """)

    # Create attendance_sessions table
    conn.execute("""
    CREATE TABLE IF NOT EXISTS attendance_sessions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT UNIQUE NOT NULL,
        teacher_id TEXT NOT NULL,
        subject TEXT NOT NULL,
        branch TEXT NOT NULL,
        semester INTEGER NOT NULL,
        class_token TEXT NOT NULL,
        qr_code TEXT NOT NULL,
        start_time TEXT NOT NULL,
        expiry_time TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'active'
    )
    """)
    
    # Create admin table
    conn.execute("""
    CREATE TABLE IF NOT EXISTS admins(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        name TEXT,
        password TEXT NOT NULL,
        email TEXT,
        phone TEXT,
        address TEXT,
        profile_photo TEXT
    )
    """)
    
    # Create parent table
    conn.execute("""
    CREATE TABLE IF NOT EXISTS parents(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL
    )
    """)
    
    # Create teacher table
    conn.execute("""
    CREATE TABLE IF NOT EXISTS teachers(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        password TEXT NOT NULL,
        email TEXT,
        phone TEXT,
        address TEXT,
        department TEXT,
        bio TEXT,
        profile_photo TEXT
    )
    """)
    
    # Settings and secondary tables
    conn.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('website_name', 'University Management System')")
    conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('max_login_attempts', '5')")
    conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('backup_enabled', 'true')")
    conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('session_timeout', '30')")
    conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('theme_toggle_enabled', 'true')")
    
    conn.execute("""
    CREATE TABLE IF NOT EXISTS announcements(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        date TEXT NOT NULL,
        target_role TEXT DEFAULT 'all'
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS timetable(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        branch TEXT NOT NULL,
        semester INTEGER NOT NULL,
        day TEXT NOT NULL,
        time_slot TEXT NOT NULL,
        subject TEXT NOT NULL,
        faculty TEXT NOT NULL,
        faculty_id TEXT,
        room TEXT NOT NULL
    )
    """)
    
    conn.execute("""
    CREATE TABLE IF NOT EXISTS notifications(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_reg TEXT,
        message TEXT NOT NULL,
        link TEXT,
        is_read INTEGER DEFAULT 0,
        created_at TEXT NOT NULL
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS complaints(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_reg TEXT NOT NULL,
        subject TEXT NOT NULL,
        description TEXT NOT NULL,
        status TEXT DEFAULT 'Pending',
        date TEXT NOT NULL,
        FOREIGN KEY(student_reg) REFERENCES students(reg)
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS materials(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        subject TEXT NOT NULL,
        title TEXT NOT NULL,
        file_path TEXT NOT NULL,
        type TEXT DEFAULT 'document',
        uploaded_by TEXT,
        date TEXT NOT NULL
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS assignments(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        subject TEXT NOT NULL,
        title TEXT NOT NULL,
        deadline TEXT NOT NULL,
        file_path TEXT
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS assignment_submissions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        assignment_id INTEGER NOT NULL,
        student_reg TEXT NOT NULL,
        file_path TEXT NOT NULL,
        feedback TEXT,
        grade TEXT,
        submitted_at TEXT NOT NULL,
        FOREIGN KEY(assignment_id) REFERENCES assignments(id),
        FOREIGN KEY(student_reg) REFERENCES students(reg)
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS exam_schedules(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        branch TEXT NOT NULL,
        semester INTEGER NOT NULL,
        subject TEXT NOT NULL,
        exam_date TEXT NOT NULL,
        start_time TEXT NOT NULL,
        end_time TEXT NOT NULL,
        room TEXT NOT NULL
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS exam_results(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_reg TEXT NOT NULL,
        branch TEXT NOT NULL,
        semester INTEGER NOT NULL,
        subject TEXT NOT NULL,
        marks_obtained INTEGER NOT NULL,
        total_marks INTEGER NOT NULL,
        grade TEXT NOT NULL,
        remarks TEXT,
        FOREIGN KEY(student_reg) REFERENCES students(reg)
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS fee_payments(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_reg TEXT NOT NULL,
        amount REAL NOT NULL,
        fee_type TEXT DEFAULT 'College Fee',
        payment_date TEXT NOT NULL,
        transaction_id TEXT NOT NULL,
        status TEXT DEFAULT 'Completed',
        FOREIGN KEY(student_reg) REFERENCES students(reg)
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS messages(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sender_id TEXT NOT NULL,
        receiver_id TEXT NOT NULL,
        subject TEXT NOT NULL,
        content TEXT NOT NULL,
        sent_at TEXT NOT NULL,
        is_read INTEGER DEFAULT 0
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS placements(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        company_name TEXT NOT NULL,
        job_title TEXT NOT NULL,
        description TEXT NOT NULL,
        eligibility TEXT NOT NULL,
        deadline TEXT NOT NULL,
        posted_at TEXT NOT NULL
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS placement_applications(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_reg TEXT NOT NULL,
        placement_id INTEGER NOT NULL,
        applied_at TEXT NOT NULL,
        FOREIGN KEY(student_reg) REFERENCES students(reg),
        FOREIGN KEY(placement_id) REFERENCES placements(id)
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS announcements(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        type TEXT DEFAULT 'info',
        posted_at TEXT NOT NULL
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS system_alerts(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        type TEXT DEFAULT 'info',
        user_id TEXT,
        date TEXT NOT NULL
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS online_classes(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        subject TEXT,
        teacher_id TEXT NOT NULL,
        teacher_name TEXT NOT NULL,
        platform TEXT NOT NULL,
        link TEXT NOT NULL,
        class_date TEXT NOT NULL,
        class_time TEXT NOT NULL,
        target_branch TEXT NOT NULL,
        target_semester INTEGER,
        created_at TEXT NOT NULL
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS online_tests(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        subject TEXT NOT NULL,
        teacher_id TEXT NOT NULL,
        target_branch TEXT NOT NULL,
        target_semester INTEGER,
        duration_minutes INTEGER,
        deadline TEXT,
        created_at TEXT
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS online_test_questions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        test_id INTEGER NOT NULL,
        question_text TEXT NOT NULL,
        max_marks INTEGER NOT NULL,
        FOREIGN KEY(test_id) REFERENCES online_tests(id)
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS online_test_submissions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        test_id INTEGER NOT NULL,
        student_reg TEXT NOT NULL,
        status TEXT DEFAULT 'submitted',
        total_marks INTEGER DEFAULT 0,
        submitted_at TEXT NOT NULL,
        FOREIGN KEY(test_id) REFERENCES online_tests(id)
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS online_test_answers(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        submission_id INTEGER NOT NULL,
        question_id INTEGER NOT NULL,
        answer_text TEXT NOT NULL,
        marks_obtained INTEGER DEFAULT 0,
        teacher_feedback TEXT,
        FOREIGN KEY(submission_id) REFERENCES online_test_submissions(id),
        FOREIGN KEY(question_id) REFERENCES online_test_questions(id)
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS leave_applications(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_reg TEXT NOT NULL,
        leave_type TEXT NOT NULL,
        from_date TEXT NOT NULL,
        to_date TEXT NOT NULL,
        days INTEGER NOT NULL DEFAULT 1,
        reason TEXT NOT NULL,
        status TEXT DEFAULT 'Pending',
        remarks TEXT,
        reviewed_by TEXT,
        reviewed_at TEXT,
        applied_at TEXT NOT NULL,
        FOREIGN KEY(student_reg) REFERENCES students(reg)
    )
    """)

    conn.commit()
    conn.close()
    
    # Run migrations to catch up
    migrate_db()

    # Create performance indexes
    conn = sqlite3.connect("students.db")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_attendance_reg ON attendance(reg)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_attendance_date ON attendance(date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_attendance_reg_date ON attendance(reg, date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_exam_results_student_reg ON exam_results(student_reg)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_fee_payments_student_reg ON fee_payments(student_reg)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_assignment_submissions_assign ON assignment_submissions(assignment_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_assignment_submissions_reg ON assignment_submissions(student_reg)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_timetable_branch_sem ON timetable(branch, semester)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_timetable_faculty ON timetable(faculty_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_sender ON messages(sender_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_receiver ON messages(receiver_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_leave_student_reg ON leave_applications(student_reg)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_placement_apps_reg ON placement_applications(student_reg)")
    conn.commit()
    conn.close()

def add_sample_students():
    """Add B.Tech sample student data"""
    conn = sqlite3.connect("students.db")
    cur = conn.cursor()
    
    try:
        cur.execute("SELECT COUNT(*) FROM students")
        count = cur.fetchone()[0]
        
        # Always sync fees to 100k and 2k regardless of existing count
        cur.execute("UPDATE students SET fee = 100000.0, exam_fee = 2000.0")
        conn.commit()
        
        if count > 0:
            conn.close()
            return
    except Exception as e:
        print(f"Error checking/syncing students table: {e}")
        conn.close()
        return
    
    students = [
        ("Rajesh Kumar", "2401001", "CSE", 3, 85, 90, 78, 88, 92, 45, 100000, 2000),
        ("Priya Sharma", "2401002", "ECE", 3, 92, 88, 95, 90, 87, 48, 100000, 2000),
        ("Amit Singh", "2401003", "ME", 3, 75, 80, 72, 78, 85, 40, 100000, 2000),
        ("Neha Gupta", "2401004", "CE", 3, 88, 91, 89, 92, 90, 47, 100000, 2000),
        ("Vikram Patel", "2401005", "EE", 3, 70, 75, 68, 72, 76, 38, 100000, 2000),
        ("Ananya Verma", "2401006", "CSE", 3, 95, 93, 97, 94, 96, 49, 100000, 2000),
        ("Rohan Joshi", "2401007", "ECE", 3, 82, 85, 80, 83, 81, 44, 100000, 2000),
        ("Divya Nair", "2401008", "ME", 3, 89, 87, 91, 88, 86, 46, 100000, 2000),
        ("Arjun Desai", "2401009", "CE", 3, 78, 81, 76, 79, 82, 42, 100000, 2000),
        ("Pooja Bhat", "2401010", "EE", 3, 91, 89, 93, 90, 92, 48, 100000, 2000),
    ]
    
    default_hash = generate_password_hash('student123')
    for name, reg, branch, semester, m1, m2, m3, m4, m5, practical_marks, fee, exam_fee in students:
        total = m1 + m2 + m3 + m4 + m5
        avg = total / 5
        grade = "A" if avg >= 75 else "B" if avg >= 60 else "C" if avg >= 40 else "Fail"
        
        try:
            cur.execute("""
                INSERT INTO students 
                (name, reg, branch, semester, m1, m2, m3, m4, m5, practical_marks, total, avg, grade, fee, exam_fee, password)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (name, reg, branch, semester, m1, m2, m3, m4, m5, practical_marks, total, avg, grade, fee, exam_fee, default_hash))
        except Exception as e:
            print(f"Error inserting student {name}: {e}")
    
    conn.commit()
    conn.close()

def add_sample_admins():
    """Add sample admin accounts"""
    conn = sqlite3.connect("students.db")
    cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) FROM admins")
        if cur.fetchone()[0] == 0:
            cur.execute("INSERT INTO admins (username, password) VALUES (?, ?)", ("admin", generate_password_hash("admin123")))
            cur.execute("INSERT INTO admins (username, password) VALUES (?, ?)", ("alok", generate_password_hash("alok123")))
            cur.execute("INSERT INTO admins (username, password) VALUES (?, ?)", ("priya", generate_password_hash("priya123")))
            cur.execute("INSERT INTO admins (username, password) VALUES (?, ?)", ("kala", generate_password_hash("kala123")))
            conn.commit()
    except Exception as e:
        print(f"Error inserting sample admins: {e}")
    conn.close()

def add_sample_teachers():
    """Add sample teacher accounts (40 unique members)"""
    conn = sqlite3.connect("students.db")
    cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) FROM teachers")
        count = cur.fetchone()[0]
        if count > 30: # If we already have the expanded list, skip
            conn.close()
            return
            
        faculty = [
            ("mehta", "Dr. Mehta"), ("singh", "Prof. Singh"), ("rao", "Dr. Rao"),
            ("kumar", "Prof. Kumar"), ("jane", "Dr. Jane"), ("sharma", "Dr. Sharma"),
            ("verma", "Prof. Verma"), ("gupta", "Dr. Gupta"), ("patel", "Prof. Patel"),
            ("nair", "Dr. Nair"), ("reddy", "Prof. Reddy"), ("joshi", "Dr. Joshi"),
            ("dutta", "Prof. Dutta"), ("iyer", "Dr. Iyer"), ("das", "Prof. Das"),
            ("menon", "Dr. Menon"), ("bose", "Dr. Bose"), ("chakraborty", "Prof. Chakraborty"),
            ("mishra", "Dr. Mishra"), ("kaur", "Prof. Kaur"), ("malhotra", "Dr. Malhotra"),
            ("fernandez", "Prof. Fernandez"), ("swamy", "Dr. Swamy"), ("hegde", "Prof. Hegde"),
            ("kulkarni", "Dr. Kulkarni"), ("pandey", "Prof. Pandey"), ("tyagi", "Dr. Tyagi"),
            ("sethi", "Prof. Sethi"), ("chopra", "Dr. Chopra"), ("mukherjee", "Prof. Mukherjee"),
            ("banerjee", "Dr. Banerjee"), ("chatterjee", "Prof. Chatterjee"), ("ghosh", "Dr. Ghosh"),
            ("sen", "Prof. Sen"), ("roy", "Dr. Roy"), ("majumdar", "Prof. Majumdar"),
            ("bhattacharya", "Dr. Bhattacharya"), ("ganguly", "Prof. Ganguly"), ("pal", "Dr. Pal"),
            ("goswami", "Prof. Goswami")
        ]
        pw_hash = generate_password_hash("teacher123")
        for username, name in faculty:
            cur.execute("INSERT OR IGNORE INTO teachers (username, name, password) VALUES (?, ?, ?)", (username, name, pw_hash))
        conn.commit()
    except Exception as e:
        print(f"Error inserting sample teachers: {e}")
    conn.close()

def add_sample_parents():
    """Add sample parent accounts corresponding to the sample students"""
    conn = sqlite3.connect("students.db")
    cur = conn.cursor()
    try:
        pw_hash = generate_password_hash("parent123")
        for reg in ["2401001", "2401002", "2401003", "2401004", "2401005", "2401006", "2401007", "2401008", "2401009", "2401010"]:
            username = f"parent_{reg}"
            cur.execute("INSERT OR IGNORE INTO parents (username, password) VALUES (?, ?)", (username, pw_hash))
        conn.commit()
    except Exception as e:
        print(f"Error inserting sample parents: {e}")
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

def add_sample_timetable():
    """Add advanced sequential timetable data for all 8 semesters across 5 branches"""
    conn = sqlite3.connect("students.db")
    cur = conn.cursor()
    
    try:
        cur.execute("SELECT COUNT(*) FROM timetable")
        if cur.fetchone()[0] > 200: # Already has comprehensive timetable
            conn.close()
            return
            
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
        slots_time = ["09:00 - 10:00", "10:00 - 11:00", "11:15 - 12:15", "02:00 - 03:00"]
        
        # Extended Faculty Pool
        faculty_pool = [
            ("Dr. Mehta", "mehta"), ("Prof. Singh", "singh"), ("Dr. Rao", "rao"), ("Prof. Kumar", "kumar"),
            ("Dr. Jane", "jane"), ("Dr. Sharma", "sharma"), ("Prof. Verma", "verma"), ("Dr. Gupta", "gupta"),
            ("Prof. Patel", "patel"), ("Dr. Nair", "nair"), ("Prof. Reddy", "reddy"), ("Dr. Joshi", "joshi"),
            ("Prof. Dutta", "dutta"), ("Dr. Iyer", "iyer"), ("Prof. Das", "das"), ("Dr. Menon", "menon"),
            ("Dr. Bose", "bose"), ("Prof. Chakraborty", "chakraborty"), ("Dr. Mishra", "mishra"), ("Prof. Kaur", "kaur"),
            ("Dr. Malhotra", "malhotra"), ("Prof. Fernandez", "fernandez"), ("Dr. Swamy", "swamy"), ("Prof. Hegde", "hegde"),
            ("Dr. Kulkarni", "kulkarni"), ("Prof. Pandey", "pandey"), ("Dr. Tyagi", "tyagi"), ("Prof. Sethi", "sethi"),
            ("Dr. Chopra", "chopra"), ("Prof. Mukherjee", "mukherjee"), ("Dr. Banerjee", "banerjee"), ("Prof. Chatterjee", "chatterjee"),
            ("Dr. Ghosh", "ghosh"), ("Prof. Sen", "sen"), ("Dr. Roy", "roy"), ("Prof. Majumdar", "majumdar"),
            ("Dr. Bhattacharya", "bhattacharya"), ("Prof. Ganguly", "ganguly"), ("Dr. Pal", "pal"), ("Prof. Goswami", "goswami")
        ]
        
        # curriculum data is now imported from modules.db
        curriculum = CURRICULUM
        
        import random
        for branch, semesters in curriculum.items():
            for sem_num, subjects in semesters.items():
                for day in days:
                    # Randomize faculty for each semester session to use full pool
                    random.shuffle(faculty_pool)
                    for i, time in enumerate(slots_time):
                        # Sequential subject from the semester list
                        subject = subjects[i % len(subjects)]
                        fac_name, fac_id = faculty_pool[i % len(faculty_pool)]
                        room = f"{100 * sem_num + random.randint(1, 20)}{branch[0]}"
                        
                        cur.execute("""
                            INSERT INTO timetable (branch, semester, day, time_slot, subject, faculty, faculty_id, room)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """, (branch, sem_num, day, time, subject, fac_name, fac_id, room))
        
        conn.commit()
    except Exception as e:
        print(f"Error generating advanced curriculum: {e}")
    conn.close()

# Database content processor for settings
@app.context_processor
def inject_settings():
    settings_dict = {}
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT key, value FROM settings")
        rows = cur.fetchall()
        conn.close()
        for row in rows:
            settings_dict[row['key']] = row['value']
    except Exception:
        pass
    
    # Fallback/defaults
    if 'website_name' not in settings_dict:
        settings_dict['website_name'] = 'University Management System'
    if 'theme_toggle_enabled' not in settings_dict:
        settings_dict['theme_toggle_enabled'] = 'true'
        
    return dict(settings=settings_dict, website_name=settings_dict['website_name'])


from modules.auth import auth_bp
from modules.dashboard import dashboard_bp
from modules.attendance import attendance_bp
from modules.assignments import assignments_bp
from modules.exam import exam_bp
from modules.complaints import complaints_bp
from modules.fees import fees_bp
from modules.messages import messages_bp
from modules.placements import placements_bp
from modules.online_classes import online_classes_bp
from modules.online_tests import online_tests_bp
from modules.leave import leave_bp
from modules.ai_assistant import ai_assistant_bp


app.register_blueprint(auth_bp)
app.register_blueprint(dashboard_bp)
app.register_blueprint(attendance_bp)
app.register_blueprint(assignments_bp)
app.register_blueprint(exam_bp)
app.register_blueprint(complaints_bp)
app.register_blueprint(fees_bp)
app.register_blueprint(messages_bp)
app.register_blueprint(placements_bp)
app.register_blueprint(online_classes_bp)
app.register_blueprint(online_tests_bp)
app.register_blueprint(leave_bp)
app.register_blueprint(ai_assistant_bp)


@app.before_request
def make_session_permanent():
    session.permanent = True
    from modules.db import get_setting
    try:
        timeout_mins = int(get_setting('session_timeout', 30))
    except (ValueError, TypeError):
        timeout_mins = 30
    app.permanent_session_lifetime = timedelta(minutes=timeout_mins)

# ---------------- RUN ----------------
if __name__ == "__main__":
    try:
        init_db()
        add_sample_students()
        add_sample_admins()
        add_sample_teachers()
        add_sample_parents()
        add_sample_attendance()
        add_sample_timetable()
        print("[OK] Database initialized & sample data added successfully")
    except Exception as e:
        print(f"Error during initialization: {e}")
    app.run(host="0.0.0.0", port=5000, debug=os.environ.get('FLASK_DEBUG', 'False').lower() == 'true')
