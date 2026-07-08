import sqlite3
from flask import session, flash, redirect, url_for
from functools import wraps
import random
import time
from datetime import datetime

# Simulated OTP Storage { 'user_id': {'otp': '123456', 'expires': timestamp} }
OTP_STORE = {}

SUBJECTS = {
    "m1": "Programming Fundamentals",
    "m2": "Data Structures",
    "m3": "Database Management",
    "m4": "Web Development",
    "m5": "Software Engineering"
}

CURRICULUM = {
    "CSE": {
        1: ["Intro to C", "Engineering Physics", "Math I", "Professional Comm."],
        2: ["OOP with Java", "Digital Logic", "Math II", "Data Structures Basics"],
        3: ["Data Structures Adv", "Discrete Math", "Comp. Organization", "Analog Electronics"],
        4: ["Operating Systems", "Algorithms", "Theory of Comp.", "Web Tech I"],
        5: ["DBMS", "Software Eng.", "Microprocessors", "Comp. Networks"],
        6: ["Compiler Design", "Soft Computing", "Web Tech II", "AI Basics"],
        7: ["AI & ML", "Cloud Computing", "Cyber Security", "Data Mining"],
        8: ["Deep Learning", "NLP", "Blockchain", "Distributed Systems"]
    },
    "ECE": {
        1: ["Basic Electronics", "Applied Chem.", "Math I", "Eng. Graphics"],
        2: ["Circuit Theory", "Digital Systems", "Math II", "C Programming"],
        3: ["Analog Comm.", "Signals & Sys.", "Solid State Dev.", "Math III"],
        4: ["Microcontrollers", "EM Waves", "Control Systems", "Digital Comm."],
        5: ["VLSI Design", "Antennas", "DSP", "Optical Fiber Comms"],
        6: ["Wireless Comms", "Embedded Sys.", "Nanotechnology", "Computer Org."],
        7: ["IoT Systems", "SATCOM", "RF Engineering", "Mobile Networks"],
        8: ["5G Wireless", "Quantum Electronics", "Neural Networks", "Cognitive Radio"]
    },
    "ME": {
        1: ["Eng. Mechanics", "Workshop Practice", "Math I", "Physics I"],
        2: ["Thermodynamics", "Material Science", "Math II", "Env. Studies"],
        3: ["Fluid Mechanics", "Dynamics", "Strength of Mat.", "Machine Drawing"],
        4: ["Heat Transfer", "Manufacturing Processes", "Kinematics", "Applied Math"],
        5: ["IC Engines", "Machine Design I", "Instrumentation", "Metrology"],
        6: ["Refrigeration", "Machine Design II", "Mechatronics", "Operations Res."],
        7: ["Robotics", "CAD/CAM", "CIM", "Auto. Engineering"],
        8: ["Power Plants", "Renewable Energy", "Tribology", "Aerodynamics"]
    },
    "CE": {
        1: ["Intro to Civil", "Surveying I", "Math I", "Basic Mech."],
        2: ["Construct. Tech.", "Surveying II", "Math II", "Applied Geology"],
        3: ["Structural Analysis I", "Fluid Mech.", "Concrete Tech.", "Solid Mechanics"],
        4: ["Design of RCC", "Hydrology", "Geotech I", "Advanced Surveying"],
        5: ["Steel Structures", "Environmental Eng. I", "Geotech II", "Transp. Eng. I"],
        6: ["Structural Analysis II", "Environmental Eng. II", "Hydraulic Mach.", "Transp. Eng. II"],
        7: ["Estimation & Cost", "Pre-stressed Concrete", "Waste Management", "Seismic Design"],
        8: ["Seismic Retrofitting", "Urban Planning", "Bridge Eng.", "Water Resources"]
    },
    "EE": {
        1: ["Basic EE", "Physics II", "Math I", "Computing Basics"],
        2: ["Network Analysis", "Digital Logic EE", "Math II", "Meas. & Instru."],
        3: ["Elec. Machines I", "Power Systems I", "Control Sys I", "Electromagnets"],
        4: ["Elec. Machines II", "Power Systems II", "Control Sys II", "Analog EE"],
        5: ["Power Electronics", "Microprocessors EE", "Signals EE", "Smart Grids"],
        6: ["Switchgear & Prot.", "HVDC Trans.", "Digital Power", "Energy Audit"],
        7: ["Industrial Drive", "PLC & SCADA", "Micro-grids", "Solar PV Systems"],
        8: ["Electric Vehicles", "Non-linear Control", "Deregulation", "DSP for EE"]
    }
}

BRANCHES = {
    "CSE": "Computer Science & Engineering",
    "ECE": "Electronics & Communication Engineering",
    "ME": "Mechanical Engineering",
    "CE": "Civil Engineering",
    "EE": "Electrical Engineering"
}

RECOVERY_CODE = "recovery2026"

ALLOWED_EXTENSIONS = {
    'image': {'png', 'jpg', 'jpeg', 'gif', 'webp'},
    'document': {'pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'txt', 'zip', 'rar', 'csv'}
}

def allowed_file(filename, file_type='document'):
    if '.' not in filename:
        return False
    ext = filename.rsplit('.', 1)[1].lower()
    return ext in ALLOWED_EXTENSIONS.get(file_type, set())

def get_db_connection():
    # students.db is at the root directory where app.py runs
    conn = sqlite3.connect("students.db")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def log_alert(title, type="info", user_id=None):
    """Log a system alert/event to the database"""
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO system_alerts (title, type, user_id, date)
            VALUES (?, ?, ?, ?)
        """, (title, type, user_id, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Error logging alert: {e}")

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Please log in to access this page.", "error")
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

def role_required(roles):
    if isinstance(roles, str):
        roles = [roles]
        
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'role' not in session or session['role'] not in roles:
                flash(f"You do not have permission to access this page. Required role: {', '.join(roles)}", "error")
                return redirect(url_for('auth.login'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def get_setting(key, default=None):
    """Retrieve a setting from the database"""
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT value FROM settings WHERE key=?", (key,))
        row = cur.fetchone()
        conn.close()
        return row['value'] if row else default
    except Exception:
        return default

def update_setting(key, value):
    """Update or insert a setting"""
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Error updating setting {key}: {e}")
        return False

def run_backup():
    """Create a timestamped backup of the students.db file if enabled"""
    if get_setting('backup_enabled', 'false').lower() != 'true':
        return False
        
    import shutil
    import os
    from datetime import datetime
    
    try:
        backup_dir = "backups"
        os.makedirs(backup_dir, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = f"{backup_dir}/students_backup_{timestamp}.db"
        shutil.copy2("students.db", backup_path)
        log_alert(f"Database backup successful: {os.path.basename(backup_path)}", type="success")
        return True
    except Exception as e:
        log_alert(f"Database backup failed: {str(e)}", type="danger")
        return False

def student_exists(reg):
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM students WHERE reg=?", (reg,))
        row = cur.fetchone()
        conn.close()
        return row is not None
    except Exception:
        return False

def get_student_reg_from_parent_username(username):
    """
    Extracts the student registration number from the parent's username.
    Handles 'parent_<reg>', 'parent<reg>', 'parent<index>', and fallback to first student.
    """
    if not username:
        return None
        
    # Standard format: parent_2401001
    if '_' in username:
        parts = username.split('_')
        if len(parts) > 1 and parts[1].strip():
            reg_candidate = parts[1].strip()
            if student_exists(reg_candidate):
                return reg_candidate
            
    # Check if there are digits in the username
    import re
    match = re.search(r'\d+', username)
    if match:
        digits = match.group()
        # If it's a full registration number or close to it, check if it exists
        if len(digits) >= 6:
            if student_exists(digits):
                return digits
        
        # Try as 1-based index (e.g. parent1 -> index 0)
        try:
            index = int(digits) - 1
            if index >= 0:
                conn = get_db_connection()
                cur = conn.cursor()
                cur.execute("SELECT reg FROM students ORDER BY reg LIMIT 1 OFFSET ?", (index,))
                row = cur.fetchone()
                conn.close()
                if row:
                    return row['reg']
        except Exception:
            pass

    # Default fallback: if username is just 'parent' or similar, return the first student's reg
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT reg FROM students ORDER BY reg LIMIT 1")
        row = cur.fetchone()
        conn.close()
        if row:
            return row['reg']
    except Exception:
        pass
        
    return None

