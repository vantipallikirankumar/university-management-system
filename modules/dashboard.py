from flask import Blueprint, render_template, request, redirect, session, flash, url_for, current_app
from werkzeug.utils import secure_filename
import os
from modules.db import get_db_connection, login_required, role_required, SUBJECTS, BRANCHES, allowed_file, get_student_reg_from_parent_username

dashboard_bp = Blueprint('dashboard', __name__)

import random

QUOTES = [
    {"text": "Education is the passport to the future, for tomorrow belongs to those who prepare for it today.", "author": "Malcolm X"},
    {"text": "The beautiful thing about learning is that no one can take it away from you.", "author": "B.B. King"},
    {"text": "Live as if you were to die tomorrow. Learn as if you were to live forever.", "author": "Mahatma Gandhi"},
    {"text": "The function of education is to teach one to think intensively and to think critically.", "author": "Martin Luther King Jr."},
    {"text": "An investment in knowledge pays the best interest.", "author": "Benjamin Franklin"}
]

@dashboard_bp.route("/admin")
@login_required
@role_required('admin')
def admin():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM students ORDER BY reg")
    all_students = cur.fetchall()
    
    cur.execute("SELECT * FROM announcements ORDER BY date DESC LIMIT 5")
    announcements = cur.fetchall()
    
    # Real metrics
    cur.execute("SELECT COUNT(id) FROM complaints WHERE status='Pending'")
    pending_complaints = cur.fetchone()[0] or 0
    
    cur.execute("SELECT SUM(amount) FROM fee_payments WHERE status='Completed'")
    total_revenue = cur.fetchone()[0] or 0
    
    # Real system alerts
    cur.execute("SELECT * FROM system_alerts ORDER BY date DESC LIMIT 5")
    system_alerts = cur.fetchall()
    
    conn.close()
    return render_template("admin.html", 
                           students=all_students, 
                           subjects=SUBJECTS, 
                           branches=BRANCHES, 
                           announcements=announcements,
                           pending_complaints=pending_complaints,
                           total_revenue=total_revenue,
                           system_alerts=system_alerts)

@dashboard_bp.route("/manage_users")
@login_required
@role_required('admin')
def manage_users():
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Fetch all types of users with lock status
    cur.execute("SELECT reg as id, name, branch, semester, 'student' as role, is_locked FROM students")
    students = cur.fetchall()
    
    cur.execute("SELECT username as id, name, department, 'teacher' as role, is_locked FROM teachers")
    teachers = cur.fetchall()
    
    cur.execute("SELECT username as id, name, 'admin' as role, is_locked FROM admins")
    admins = cur.fetchall()
    
    conn.close()
    return render_template("admin_users.html", students=students, teachers=teachers, admins=admins, branches=BRANCHES)

@dashboard_bp.route("/unlock_user/<role>/<user_id>", methods=["POST"])
@login_required
@role_required('admin')
def unlock_user(role, user_id):
    config = {
        "admin": {"table": "admins", "id_col": "username"},
        "teacher": {"table": "teachers", "id_col": "username"},
        "student": {"table": "students", "id_col": "reg"}
    }
    
    cfg = config.get(role)
    if not cfg:
        flash("Invalid role specified.", "error")
        return redirect(url_for('dashboard.manage_users'))
        
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(f"UPDATE {cfg['table']} SET login_attempts = 0, is_locked = 0 WHERE {cfg['id_col']} = ?", (user_id,))
        conn.commit()
        conn.close()
        
        from modules.db import log_alert
        log_alert(f"Account UNLOCKED by Admin: {user_id} ({role})", type="success")
        flash(f"Account for {user_id} has been unlocked.", "success")
    except Exception as e:
        flash(f"Error unlocking account: {str(e)}", "error")
        
    return redirect(url_for('dashboard.manage_users'))

@dashboard_bp.route("/delete_user/<role>/<user_id>", methods=["POST"])
@login_required
@role_required('admin')
def delete_user(role, user_id):
    # Prevent self-deletion
    if role == 'admin' and user_id == session.get('user_id'):
        flash("You cannot delete your own account.", "error")
        return redirect(url_for('dashboard.manage_users'))
        
    conn = get_db_connection()
    cur = conn.cursor()
    
    table_map = {
        'student': {'table': 'students', 'id_col': 'reg'},
        'teacher': {'table': 'teachers', 'id_col': 'username'},
        'admin':   {'table': 'admins',   'id_col': 'username'}
    }
    
    config = table_map.get(role)
    if config:
        try:
            cur.execute(f"DELETE FROM {config['table']} WHERE {config['id_col']} = ?", (user_id,))
            conn.commit()
            flash(f"User {user_id} ({role}) deleted successfully.", "success")
        except Exception as e:
            flash(f"Error deleting user: {str(e)}", "error")
            
    conn.close()
    return redirect(url_for('dashboard.manage_users'))

@dashboard_bp.route("/register_user", methods=["POST"])
@login_required
@role_required('admin')
def register_user():
    role = request.form.get('role')
    user_id = request.form.get('user_id')
    name = request.form.get('name')
    password = request.form.get('password')
    
    if not all([role, user_id, name, password]):
        flash("All fields are required.", "error")
        return redirect(url_for('dashboard.manage_users'))

    conn = get_db_connection()
    cur = conn.cursor()
    
    try:
        from werkzeug.security import generate_password_hash
        pw_hash = generate_password_hash(password)
        
        if role == 'student':
            branch = request.form.get('branch')
            semester = request.form.get('semester')
            cur.execute("INSERT INTO students (reg, name, password, branch, semester) VALUES (?, ?, ?, ?, ?)",
                       (user_id, name, pw_hash, branch, semester))
        elif role == 'teacher':
            dept = request.form.get('department', 'Academic')
            cur.execute("INSERT INTO teachers (username, name, password, department) VALUES (?, ?, ?, ?)",
                       (user_id, name, pw_hash, dept))
        elif role == 'admin':
            cur.execute("INSERT INTO admins (username, name, password) VALUES (?, ?, ?)",
                       (user_id, name, pw_hash))
        
        conn.commit()
        from modules.db import log_alert
        log_alert(f"New {role} registered: {user_id}", type="success")
        flash(f"Successfully registered {role}: {name} ({user_id})", "success")
    except Exception as e:
        flash(f"Registration failed: {str(e)}", "error")
    finally:
        conn.close()
        
    return redirect(url_for('dashboard.manage_users'))

@dashboard_bp.route("/edit_user/<role>/<user_id>", methods=["POST"])
@login_required
@role_required('admin')
def edit_user(role, user_id):
    name = request.form.get('name')
    
    conn = get_db_connection()
    cur = conn.cursor()
    
    try:
        if role == 'student':
            branch = request.form.get('branch')
            semester = request.form.get('semester')
            cur.execute("UPDATE students SET name=?, branch=?, semester=? WHERE reg=?",
                       (name, branch, semester, user_id))
        elif role == 'teacher':
            dept = request.form.get('department')
            cur.execute("UPDATE teachers SET name=?, department=? WHERE username=?",
                       (name, dept, user_id))
        elif role == 'admin':
            cur.execute("UPDATE admins SET name=? WHERE username=?",
                       (name, user_id))
        
        conn.commit()
        flash(f"Successfully updated {role}: {name} ({user_id})", "success")
    except Exception as e:
        flash(f"Update failed: {str(e)}", "error")
    finally:
        conn.close()
        
    return redirect(url_for('dashboard.manage_users'))

@dashboard_bp.route("/teacher")
@login_required
@role_required('teacher')
def teacher():
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Get assigned students (for simplicity, all students in this demo, but could be filtered by branch)
    cur.execute("SELECT * FROM students ORDER BY reg")
    all_students = cur.fetchall()
    
    # Get teacher's schedule for today
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    today_day = days[datetime.now().weekday()]
    
    cur.execute("""
        SELECT * FROM timetable 
        WHERE faculty_id = ? AND day = ?
        ORDER BY time_slot
    """, (session['user_id'], today_day))
    today_classes = cur.fetchall()
    
    cur.execute("SELECT * FROM announcements ORDER BY date DESC LIMIT 5")
    announcements = cur.fetchall()

    # Get subjects taught by this teacher
    cur.execute("SELECT DISTINCT subject FROM timetable WHERE faculty_id=?", (session['user_id'],))
    my_subjects = [row['subject'] for row in cur.fetchall()]
    
    pending_submissions = 0
    if my_subjects:
        placeholders = ','.join('?' for _ in my_subjects)
        cur.execute(f"""
            SELECT COUNT(s.id) 
            FROM assignment_submissions s
            JOIN assignments a ON s.assignment_id = a.id
            WHERE a.subject IN ({placeholders}) AND (s.grade IS NULL OR s.grade = '')
        """, my_subjects)
        pending_submissions = cur.fetchone()[0] or 0
    
    # Check if there is an active attendance session for this teacher
    current_time_str = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    cur.execute("""
        SELECT * FROM attendance_sessions 
        WHERE teacher_id = ? AND status = 'active' AND expiry_time > ?
        ORDER BY start_time DESC LIMIT 1
    """, (session['user_id'], current_time_str))
    active_session = cur.fetchone()
    
    remaining_seconds = 0
    present_count = 0
    if active_session:
        expiry = datetime.strptime(active_session['expiry_time'], "%Y-%m-%dT%H:%M:%S")
        remaining_seconds = max(0, int((expiry - datetime.now()).total_seconds()))
        
        cur.execute("SELECT COUNT(*) FROM attendance WHERE session_id = ? AND status = 'Present'", (active_session['session_id'],))
        present_count = cur.fetchone()[0] or 0

    conn.close()
    return render_template("teacher.html", 
                           students=all_students, 
                           today_classes=today_classes,
                           announcements=announcements,
                           pending_submissions=pending_submissions,
                           active_session=active_session,
                           remaining_seconds=remaining_seconds,
                           present_count=present_count)

@dashboard_bp.route("/timetable")
@login_required
def timetable():
    branch = request.args.get('branch')
    semester = request.args.get('semester', type=int)
    
    conn = get_db_connection()
    cur = conn.cursor()
    
    if session['role'] == 'teacher':
        # Teachers see their own classes by default, but can filter others if needed or just see their own
        if not branch:
            cur.execute("SELECT * FROM timetable WHERE faculty_id = ? ORDER BY day, time_slot", (session['user_id'],))
        else:
            cur.execute("SELECT * FROM timetable WHERE branch = ? AND semester = ? ORDER BY day, time_slot", (branch, semester))
            
    elif session['role'] == 'student':
        # Students see their own branch/sem
        cur.execute("SELECT branch, semester FROM students WHERE reg = ?", (session['user_id'],))
        s = cur.fetchone()
        if s:
            branch = branch or s['branch']
            semester = semester or s['semester']
        cur.execute("SELECT * FROM timetable WHERE branch = ? AND semester = ? ORDER BY day, time_slot", (branch or "CSE", semester or 1))
    else:
        # Admin or fallback
        if branch and semester:
            cur.execute("SELECT * FROM timetable WHERE branch = ? AND semester = ? ORDER BY day, time_slot", (branch, semester))
        else:
            cur.execute("SELECT * FROM timetable ORDER BY branch, semester, day, time_slot")
        
    timetable_data = cur.fetchall()
    conn.close()
    
    return render_template("timetable.html", 
                           timetable=timetable_data, 
                           branch=branch, 
                           semester=semester)

from datetime import datetime

@dashboard_bp.route("/add_announcement", methods=["POST"])
@login_required
@role_required('admin')
def add_announcement():
    try:
        title = request.form["title"]
        content = request.form["content"]
        announcement_type = request.form.get("type", "info")
        posted_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        conn = get_db_connection()
        conn.execute("""
            INSERT INTO announcements (title, content, target_role, date)
            VALUES (?, ?, ?, ?)
        """, (title, content, announcement_type, posted_at))
        conn.commit()
        conn.close()

        flash("Announcement posted successfully!", "success")
        return redirect(url_for('dashboard.admin'))
    except Exception as e:
        flash(f"Error: {str(e)}", "error")
        return redirect(url_for('dashboard.admin'))

@dashboard_bp.route("/add", methods=["POST"])
@login_required
@role_required('admin')
def add_student():
    try:
        name = request.form["name"]
        reg = request.form["reg"]
        branch = request.form.get("branch", "CSE")
        semester = int(request.form.get("semester", 1))
        # Academic marks are no longer entered on registration
        m1 = m2 = m3 = m4 = m5 = 0
        practical_marks = 0
        fee = float(request.form.get("fee", 0))

        total = 0
        avg = 0.0
        grade = "N/A"

        from werkzeug.security import generate_password_hash
        default_pw = generate_password_hash("student123")
        
        conn = get_db_connection()
        conn.execute("""
            INSERT INTO students 
            (name, reg, branch, semester, m1, m2, m3, m4, m5, practical_marks, total, avg, grade, fee, password)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (name, reg, branch, semester, m1, m2, m3, m4, m5, practical_marks, total, avg, grade, fee, default_pw))
        conn.commit()
        conn.close()

        from modules.db import log_alert
        log_alert(f"Admin manually added student: {reg}", type="info")

        flash("Student added successfully! Default password is 'student123'.", "success")
        return redirect(url_for('dashboard.admin'))

    except Exception as e:
        flash(f"Error: {str(e)}", "error")
        return redirect(url_for('dashboard.admin'))

@dashboard_bp.route("/student", methods=["GET", "POST"])
@login_required
@role_required('student')
def student():
    data = None
    attendance = None
    reg = None
    quote = random.choice(QUOTES)
    # Initialize dashboard variables to prevent UnboundLocalError
    attendance_summary = {'present': 0, 'absent': 0, 'total': 0, 'percentage': 0}
    announcements = []
    upcoming_assignments = []
    upcoming_exams = []
    recent_messages = []
    today_schedule = []
    fee_due = 0

    if request.method == "POST":
        reg = request.form.get("reg", "")
    else:
        reg = request.args.get("reg", "")

    if reg:
        if session.get('role') == 'student' and session.get('user_id') != reg:
            flash("You can only view your own records.", "error")
            return redirect(f"/student?reg={session['user_id']}")

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM students WHERE reg=?", (reg,))
        data = cur.fetchone()
        
        if data:
            # Existing queries
            cur.execute("SELECT * FROM attendance WHERE reg=? ORDER BY date DESC", (data['reg'],))
            attendance = cur.fetchall()
            
            # Attendance Summary Calculation
            attendance_summary = {'present': 0, 'absent': 0, 'total': 0, 'percentage': 0}
            if attendance:
                present_count = sum(1 for att in attendance if att['status'].lower() == 'present')
                total_classes = len(attendance)
                attendance_summary = {
                    'present': present_count,
                    'absent': total_classes - present_count,
                    'total': total_classes,
                    'percentage': round((present_count / total_classes) * 100, 1) if total_classes > 0 else 0
                }
            
            cur.execute("SELECT * FROM announcements ORDER BY date DESC LIMIT 5")
            announcements = cur.fetchall()
            
            cur.execute("SELECT * FROM assignments ORDER BY deadline ASC LIMIT 3")
            upcoming_assignments = cur.fetchall()
            
            # Upcoming Exams
            cur.execute("SELECT * FROM exam_schedules WHERE branch=? AND semester=? ORDER BY exam_date ASC LIMIT 3", 
                        (data['branch'], data['semester']))
            upcoming_exams = cur.fetchall()
            
            # Latest Messages
            cur.execute("SELECT * FROM messages WHERE receiver_id=? ORDER BY sent_at DESC LIMIT 3", (data['reg'],))
            recent_messages = cur.fetchall()
            
            # Today's Schedule
            today = datetime.now().strftime("%A")
            cur.execute("SELECT * FROM timetable WHERE branch=? AND semester=? AND day=? ORDER BY time_slot ASC", 
                        (data['branch'], data['semester'], today))
            today_schedule = cur.fetchall()
            
            # Calculate actual outstanding fees (due)
            cur.execute("""
                SELECT 
                    COALESCE((SELECT SUM(amount) FROM fee_payments WHERE student_reg = ? AND fee_type = 'College Fee' AND status LIKE 'Completed%'), 0) AS paid_college,
                    COALESCE((SELECT SUM(amount) FROM fee_payments WHERE student_reg = ? AND fee_type = 'Semester Exam Fee' AND status LIKE 'Completed%'), 0) AS paid_exam
            """, (data['reg'], data['reg']))
            payment_info = cur.fetchone()
            paid_college = payment_info['paid_college'] if payment_info else 0
            paid_exam = payment_info['paid_exam'] if payment_info else 0
            
            balance_college = (data['fee'] or 0.0) - paid_college
            balance_exam = (data['exam_fee'] or 0.0) - paid_exam
            
            fee_due = max(0.0, balance_college + balance_exam)

            # Calculate dynamic CGPA from exam_results
            cur.execute("SELECT marks_obtained, total_marks FROM exam_results WHERE student_reg=?", (data['reg'],))
            exam_records = cur.fetchall()
            if exam_records:
                total_obtained = sum(r['marks_obtained'] for r in exam_records)
                total_possible = sum(r['total_marks'] for r in exam_records)
                cgpa = round((total_obtained / total_possible) * 10.0, 2) if total_possible > 0 else 0.0
            else:
                cgpa = round((data['avg'] or 0.0) / 10.0, 2)

            # Calculate assignment progress
            cur.execute("SELECT COUNT(*) FROM assignments")
            total_assignments = cur.fetchone()[0] or 0
            cur.execute("SELECT COUNT(*) FROM assignment_submissions WHERE student_reg=?", (data['reg'],))
            submitted_assignments = cur.fetchone()[0] or 0
            
            assignment_progress = {
                'total': total_assignments,
                'submitted': submitted_assignments,
                'pending': max(0, total_assignments - submitted_assignments),
                'percentage': round((submitted_assignments / total_assignments * 100), 1) if total_assignments > 0 else 0.0
            }
            
            # Check if there is an active session for the student's branch and semester
            current_time_str = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
            cur.execute("""
                SELECT s.*, t.name as teacher_name 
                FROM attendance_sessions s
                LEFT JOIN teachers t ON s.teacher_id = t.username
                WHERE s.branch=? AND s.semester=? AND s.status='active' AND s.expiry_time > ?
                ORDER BY s.start_time DESC LIMIT 1
            """, (data['branch'], data['semester'], current_time_str))
            active_session = cur.fetchone()
            
            remaining_seconds = 0
            if active_session:
                expiry = datetime.strptime(active_session['expiry_time'], "%Y-%m-%dT%H:%M:%S")
                remaining_seconds = max(0, int((expiry - datetime.now()).total_seconds()))
                
            conn.close()
        else:
            conn.close()
            cgpa = 0.0
            assignment_progress = {'total': 0, 'submitted': 0, 'pending': 0, 'percentage': 0.0}
            active_session = None
            remaining_seconds = 0
    else:
        cgpa = 0.0
        assignment_progress = {'total': 0, 'submitted': 0, 'pending': 0, 'percentage': 0.0}
        active_session = None
        remaining_seconds = 0

    return render_template("student.html", data=data, attendance=attendance, 
                           attendance_summary=attendance_summary,
                           reg=reg, subjects=SUBJECTS, branches=BRANCHES, 
                           announcements=announcements, quote=quote, 
                           upcoming_assignments=upcoming_assignments, 
                           upcoming_exams=upcoming_exams,
                           recent_messages=recent_messages,
                           fee_due=fee_due,
                           today_schedule=today_schedule,
                           cgpa=cgpa,
                           assignment_progress=assignment_progress,
                           active_session=active_session,
                           remaining_seconds=remaining_seconds)

@dashboard_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    conn = get_db_connection()
    cur = conn.cursor()
    
    role = session.get('role')
    user_id = session.get('user_id')
    
    # Map roles to tables and ID columns
    role_map = {
        'student': {'table': 'students', 'id_col': 'reg'},
        'teacher': {'table': 'teachers', 'id_col': 'username'},
        'admin':   {'table': 'admins',   'id_col': 'username'}
    }
    
    config = role_map.get(role)
    if not config:
        flash("Invalid role for profile access.", "error")
        return redirect(url_for('dashboard.index'))
        
    if request.method == "POST":
        email = request.form.get("email")
        phone = request.form.get("phone")
        address = request.form.get("address")
        name = request.form.get("name") # Only for admin/teacher potentially
        
        photo_path = None
        if "profile_photo" in request.files:
            file = request.files["profile_photo"]
            if file and file.filename != '':
                if not allowed_file(file.filename, 'image'):
                    flash("Invalid photo format. Only images (png, jpg, jpeg, gif, webp) are allowed.", "error")
                    return redirect(url_for('dashboard.profile'))
                filename = secure_filename(f"{role}_{user_id}_{file.filename}")
                upload_folder = os.path.join(current_app.root_path, 'static', 'uploads', 'profile_photos')
                os.makedirs(upload_folder, exist_ok=True)
                file_path = os.path.join(upload_folder, filename)
                file.save(file_path)
                photo_path = f"uploads/profile_photos/{filename}"
                session['profile_photo'] = photo_path
        
        # Build update query dynamically based on role
        try:
            if role == 'student':
                if photo_path:
                    cur.execute("UPDATE students SET email=?, phone=?, address=?, profile_photo=? WHERE reg=?", 
                                (email, phone, address, photo_path, user_id))
                else:
                    cur.execute("UPDATE students SET email=?, phone=?, address=? WHERE reg=?", 
                                (email, phone, address, user_id))
            else:
                # Teachers and Admins can also update their display name if provided
                if photo_path:
                    cur.execute(f"UPDATE {config['table']} SET name=?, email=?, phone=?, address=?, profile_photo=? WHERE {config['id_col']}=?", 
                                (name or session['name'], email, phone, address, photo_path, user_id))
                else:
                    cur.execute(f"UPDATE {config['table']} SET name=?, email=?, phone=?, address=? WHERE {config['id_col']}=?", 
                                (name or session['name'], email, phone, address, user_id))
            
            # Update session data so changes are visible immediately
            if name: session['name'] = name
            if photo_path: session['profile_photo'] = photo_path
            
            conn.commit()
            flash("Profile updated successfully!", "success")
        except Exception as e:
            flash(f"Error updating profile: {str(e)}", "error")
            
    cur.execute(f"SELECT * FROM {config['table']} WHERE {config['id_col']}=?", (user_id,))
    user_data = cur.fetchone()
    conn.close()
    
    return render_template("profile.html", user=user_data, subjects=SUBJECTS)

@dashboard_bp.route("/update_settings", methods=["POST"])
@login_required
@role_required('admin')
def update_settings():
    website_name = request.form.get("website_name", "").strip()
    if website_name:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('website_name', ?)", (website_name,))
        conn.commit()
        conn.close()
        flash("Website name updated successfully!", "success")
    else:
        flash("Website name cannot be empty.", "error")
    return redirect(url_for('dashboard.admin'))

@dashboard_bp.route("/add_timetable", methods=["POST"])
@login_required
@role_required('admin')
def add_timetable():
    branch = "CSE"
    semester = 1
    try:
        branch = request.form.get("branch")
        semester = int(request.form.get("semester"))
        day = request.form.get("day")
        time_slot = request.form.get("time_slot")
        subject = request.form.get("subject")
        faculty = request.form.get("faculty")
        faculty_id = request.form.get("faculty_id") # New field
        room = request.form.get("room")
        
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("DELETE FROM timetable WHERE branch=? AND semester=? AND day=? AND time_slot=?", 
                    (branch, semester, day, time_slot))
        cur.execute("""
            INSERT INTO timetable (branch, semester, day, time_slot, subject, faculty, faculty_id, room)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (branch, semester, day, time_slot, subject, faculty, faculty_id, room))
        conn.commit()
        conn.close()
        flash("Timetable slot added successfully!", "success")
    except Exception as e:
        flash(f"Error adding timetable slot: {str(e)}", "error")
        
    return redirect(url_for('dashboard.timetable', branch=branch, semester=semester))


@dashboard_bp.route("/settings")
@login_required
@role_required('admin')
def settings():
    from modules.db import get_setting
    settings_data = {
        'max_login_attempts': get_setting('max_login_attempts', 5),
        'backup_enabled': get_setting('backup_enabled', 'false'),
        'session_timeout': get_setting('session_timeout', 30)
    }
    return render_template("settings.html", settings=settings_data)

@dashboard_bp.route("/save_settings", methods=["POST"])
@login_required
@role_required('admin')
def save_settings():
    from modules.db import update_setting, log_alert
    
    max_attempts = request.form.get('max_login_attempts')
    backup_enabled = 'true' if request.form.get('backup_enabled') else 'false'
    session_timeout = request.form.get('session_timeout')
    theme_toggle_enabled = 'true' if request.form.get('theme_toggle_enabled') else 'false'
    
    if max_attempts: update_setting('max_login_attempts', max_attempts)
    update_setting('backup_enabled', backup_enabled)
    if session_timeout: update_setting('session_timeout', session_timeout)
    update_setting('theme_toggle_enabled', theme_toggle_enabled)
    
    log_alert(f"System settings updated by Admin ({session['user_id']})", type="success")
    flash("System settings saved successfully!", "success")
    return redirect(url_for('dashboard.settings'))

@dashboard_bp.route("/parent")
@login_required
@role_required('parent')
def parent():
    username = session.get('user_id', '')
    if not username.startswith('parent'):
        flash("Invalid parent account setup.", "error")
        return redirect(url_for('auth.login'))
        
    student_reg = get_student_reg_from_parent_username(username)
    
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Get student info
    cur.execute("SELECT * FROM students WHERE reg=?", (student_reg,))
    student_data = cur.fetchone()
    
    if not student_data:
        conn.close()
        flash("No student record associated with this parent account.", "error")
        return redirect(url_for('auth.login'))
        
    # Get attendance
    cur.execute("SELECT * FROM attendance WHERE reg=? ORDER BY date DESC", (student_reg,))
    attendance_data = cur.fetchall()
    
    # Attendance summary
    attendance_summary = {'present': 0, 'absent': 0, 'total': 0, 'percentage': 0}
    if attendance_data:
        present_count = sum(1 for att in attendance_data if att['status'].lower() == 'present')
        total_classes = len(attendance_data)
        attendance_summary = {
            'present': present_count,
            'absent': total_classes - present_count,
            'total': total_classes,
            'percentage': round((present_count / total_classes) * 100, 1)
        }
        
    # Get grades/results
    cur.execute("SELECT * FROM exam_results WHERE student_reg=? ORDER BY subject", (student_reg,))
    exam_results = cur.fetchall()
    
    # Get fee payments
    cur.execute("SELECT * FROM fee_payments WHERE student_reg=? ORDER BY payment_date DESC", (student_reg,))
    payments = [dict(row) for row in cur.fetchall()]
    
    # Calculate outstanding fees
    total_college_fee = student_data['fee'] or 0.0
    total_exam_fee = student_data['exam_fee'] or 0.0
    
    paid_college = sum([p['amount'] for p in payments if p['fee_type'] == 'College Fee' and 'Completed' in p['status']])
    paid_exam = sum([p['amount'] for p in payments if p['fee_type'] == 'Semester Exam Fee' and 'Completed' in p['status']])
    
    balance_college = max(0.0, total_college_fee - paid_college)
    balance_exam = max(0.0, total_exam_fee - paid_exam)
    fee_due = balance_college + balance_exam
    
    # Get upcoming exam schedules for student's branch/semester
    cur.execute("""
        SELECT * FROM exam_schedules 
        WHERE branch=? AND semester=? 
        ORDER BY exam_date, start_time
    """, (student_data['branch'], student_data['semester']))
    upcoming_exams = cur.fetchall()
    
    # Get announcements
    cur.execute("SELECT * FROM announcements ORDER BY date DESC LIMIT 5")
    announcements = cur.fetchall()
    
    # Simple risk check
    risk_level = "Low"
    risk_color = "success"
    risk_notes = "Student performance and attendance are on track."
    if attendance_summary['percentage'] > 0 and attendance_summary['percentage'] < 75:
        risk_level = "Medium (Attendance)"
        risk_color = "warning"
        risk_notes = "Attendance is below the recommended 75% threshold."
    if student_data['avg'] > 0 and student_data['avg'] < 50:
        if risk_level != "Low":
            risk_level = "High"
            risk_color = "danger"
            risk_notes = "Attendance is low and average grades are below 50%."
        else:
            risk_level = "Medium (Academic)"
            risk_color = "warning"
            risk_notes = "Average academic marks are below 50%."
            
    conn.close()
    
    return render_template("parent_dashboard.html",
                           student=student_data,
                           attendance=attendance_data,
                           attendance_summary=attendance_summary,
                           exam_results=exam_results,
                           payments=payments,
                           balance_college=balance_college,
                           balance_exam=balance_exam,
                           fee_due=fee_due,
                           upcoming_exams=upcoming_exams,
                           announcements=announcements,
                           risk_level=risk_level,
                           risk_color=risk_color,
                           risk_notes=risk_notes,
                           branches=BRANCHES,
                           subjects=SUBJECTS)
