from flask import Blueprint, render_template, request, redirect, session, flash, url_for
from modules.db import get_db_connection, login_required, role_required, SUBJECTS, BRANCHES
from datetime import datetime

attendance_bp = Blueprint('attendance', __name__)

@attendance_bp.route("/attendance")
@login_required
@role_required(['admin', 'teacher'])
def attendance_page():
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Get students
    cur.execute("SELECT * FROM students")
    students = cur.fetchall()
    
    # Get teacher's classes if role is teacher
    my_classes = []
    if session['role'] == 'teacher':
        cur.execute("SELECT * FROM timetable WHERE faculty_id = ? ORDER BY day, time_slot", (session['user_id'],))
        my_classes = cur.fetchall()
    elif session['role'] == 'admin':
        cur.execute("SELECT * FROM timetable ORDER BY branch, semester, day, time_slot")
        my_classes = cur.fetchall()
        
    conn.close()
    return render_template("attendance.html", 
                           students=students, 
                           my_classes=my_classes,
                           subjects=SUBJECTS, 
                           branches=BRANCHES)

@attendance_bp.route("/get_attendance/<reg>")
@login_required
@role_required(['admin', 'teacher'])
def get_attendance(reg):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM students WHERE reg=?", (reg,))
    student = cur.fetchone()
    cur.execute("SELECT * FROM attendance WHERE reg=? ORDER BY date DESC", (reg,))
    attendance = cur.fetchall()
    
    if attendance:
        present = sum(1 for att in attendance if att['status'] == "Present")
        total = len(attendance)
        percentage = (present / total * 100) if total > 0 else 0
    else:
        percentage = 0
    
    conn.close()
    return render_template("attendance_view.html", student=student, attendance=attendance, percentage=percentage)

@attendance_bp.route("/view_attendance")
@login_required
@role_required('student')
def view_attendance():
    reg = session.get('user_id')
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM students WHERE reg=?", (reg,))
    student = cur.fetchone()
    cur.execute("SELECT * FROM attendance WHERE reg=? ORDER BY date DESC", (reg,))
    attendance = cur.fetchall()
    
    if attendance:
        present = sum(1 for att in attendance if att['status'] == "Present")
        total = len(attendance)
        percentage = (present / total * 100) if total > 0 else 0
    else:
        percentage = 0
    
    conn.close()
    return render_template("attendance_view.html", student=student, attendance=attendance, percentage=percentage)

@attendance_bp.route("/add_attendance", methods=["POST"])
@login_required
@role_required(['admin', 'teacher'])
def add_attendance():
    try:
        reg = request.form["reg"]
        date = request.form["date"]
        status = request.form["status"]
        class_id = request.form.get("class_id")
        subject = request.form.get("subject")
        
        conn = get_db_connection()
        cur = conn.cursor()
        
        # If class_id is provided, check if attendance already exists for this specific class session
        if class_id:
            cur.execute("DELETE FROM attendance WHERE reg=? AND date=? AND class_id=?", (reg, date, class_id))
            cur.execute("INSERT INTO attendance (reg, date, status, class_id, subject) VALUES (?, ?, ?, ?, ?)", 
                        (reg, date, status, class_id, subject))
        else:
            cur.execute("DELETE FROM attendance WHERE reg=? AND date=? AND class_id IS NULL", (reg, date))
            cur.execute("INSERT INTO attendance (reg, date, status) VALUES (?, ?, ?)", (reg, date, status))
            
        conn.commit()
        conn.close()

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return ("OK", 200)
        return redirect("/attendance?success=1")
    except Exception as e:
        return f"Error: {str(e)}"

@attendance_bp.route("/attendance_by_date")
@login_required
@role_required(['admin', 'teacher'])
def attendance_by_date():
    date = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
    branch = request.args.get('branch', '')
    semester = request.args.get('semester', '')

    conn = get_db_connection()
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

@attendance_bp.route('/edit_attendance', methods=['POST'])
@login_required
@role_required(['admin', 'teacher'])
def edit_attendance():
    try:
        reg = request.form['reg']
        date = request.form['date']
        status = request.form['status']
        conn = get_db_connection()
        cur = conn.cursor()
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

@attendance_bp.route('/delete_attendance', methods=['POST'])
@login_required
@role_required(['admin', 'teacher'])
def delete_attendance():
    try:
        reg = request.form['reg']
        date = request.form['date']
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute('DELETE FROM attendance WHERE reg=? AND date=?', (reg, date))
        conn.commit()
        conn.close()
        return ("OK", 200)
    except Exception as e:
        return (str(e), 500)

@attendance_bp.route("/bulk_attendance", methods=["POST"])
@login_required
@role_required(['admin', 'teacher'])
def bulk_attendance():
    try:
        date = request.form.get("date", datetime.now().strftime("%Y-%m-%d"))
        status = request.form.get("status", "Present")
        branch = request.form.get("branch", "")
        semester = request.form.get("semester", "")
        
        conn = get_db_connection()
        cur = conn.cursor()
        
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
        
        if regs:
            cur.execute("DELETE FROM attendance WHERE date=? AND reg IN ({})".format(','.join('?' * len(regs))), 
                        [date] + regs)
            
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

@attendance_bp.route("/attendance_stats")
@login_required
@role_required(['admin', 'teacher'])
def attendance_stats():
    conn = get_db_connection()
    cur = conn.cursor()
    
    cur.execute("""
        SELECT date, status, COUNT(*) 
        FROM attendance 
        GROUP BY date, status 
        ORDER BY date DESC
    """)
    stats = cur.fetchall()
    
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

@attendance_bp.route("/export_attendance")
@login_required
@role_required(['admin', 'teacher'])
def export_attendance():
    import csv
    from io import StringIO
    
    try:
        branch = request.args.get("branch", "")
        date = request.args.get("date", "")
        
        conn = get_db_connection()
        cur = conn.cursor()
        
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

@attendance_bp.route("/attendance_report")
@login_required
@role_required(['admin', 'teacher'])
def attendance_report():
    try:
        date = request.args.get("date", datetime.now().strftime("%Y-%m-%d"))
        branch = request.args.get("branch", "")
        semester = request.args.get("semester", "")
        
        conn = get_db_connection()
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

@attendance_bp.route("/attendance_calendar/<reg>")
@login_required
def attendance_calendar(reg):
    if session.get('role') == 'student' and session.get('user_id') != reg:
        flash("You can only view your own calendar.", "error")
        return redirect(f"/attendance_calendar/{session['user_id']}")

    try:
        conn = get_db_connection()
        cur = conn.cursor()
        
        cur.execute("""
            SELECT date, status FROM attendance 
            WHERE reg=? 
            ORDER BY date DESC
            LIMIT 100
        """, (reg,))
        attendance_records = cur.fetchall()
        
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

import random
import string
import os
import json
from datetime import timedelta

@attendance_bp.route("/attendance/start", methods=["POST"])
@login_required
@role_required(['admin', 'teacher'])
def start_attendance():
    timetable_id = request.form.get("timetable_id")
    if not timetable_id:
        flash("Invalid timetable session specified.", "error")
        return redirect(url_for('dashboard.teacher'))
        
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM timetable WHERE id=?", (timetable_id,))
    slot = cur.fetchone()
    
    if not slot:
        conn.close()
        flash("Invalid timetable session specified.", "error")
        return redirect(url_for('dashboard.teacher'))
        
    # Generate 6-digit random numeric token
    token = ''.join(random.choices(string.digits, k=6))
    
    # Generate unique session ID: ATT + YYYYMMDD + 4-digit random number
    now = datetime.now()
    date_str = now.strftime("%Y%m%d")
    random_suffix = ''.join(random.choices(string.digits, k=4))
    session_id = f"ATT{date_str}{random_suffix}"
    
    # Store token with 5-minute expiry
    start_time = now.strftime("%Y-%m-%dT%H:%M:%S")
    expiry_time = (now + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%S")
    
    # QR Code data structure
    qr_data = {
        "session_id": session_id,
        "subject": slot['subject'],
        "branch": slot['branch'],
        "semester": int(slot['semester']),
        "teacher": session['user_id'],
        "created_at": start_time
    }
    qr_json = json.dumps(qr_data)
    
    # Generate QR Code image
    import qrcode
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(qr_json)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    
    # Create static directory if missing
    qrcodes_dir = os.path.join('static', 'uploads', 'qrcodes')
    os.makedirs(qrcodes_dir, exist_ok=True)
    
    qr_filename = f"{session_id}.png"
    qr_filepath = os.path.join(qrcodes_dir, qr_filename)
    img.save(qr_filepath)
    qr_code_url = f"/static/uploads/qrcodes/{qr_filename}"
    
    # Save the session to attendance_sessions
    cur.execute("""
        INSERT INTO attendance_sessions (session_id, teacher_id, subject, branch, semester, class_token, qr_code, start_time, expiry_time, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
    """, (session_id, session['user_id'], slot['subject'], slot['branch'], int(slot['semester']), token, qr_code_url, start_time, expiry_time))
    
    conn.commit()
    conn.close()
    
    flash("Attendance session started successfully!", "success")
    return redirect(url_for('dashboard.teacher'))

@attendance_bp.route("/generate_qr_session/<int:timetable_id>")
@login_required
@role_required(['admin', 'teacher'])
def generate_qr_session(timetable_id):
    # Compatibility route to handle start attendance from modals / timetables
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM timetable WHERE id=?", (timetable_id,))
    slot = cur.fetchone()
    
    if not slot:
        conn.close()
        flash("Invalid timetable session specified.", "error")
        return redirect(url_for('attendance.attendance_page'))
        
    token = ''.join(random.choices(string.digits, k=6))
    
    now = datetime.now()
    date_str = now.strftime("%Y%m%d")
    random_suffix = ''.join(random.choices(string.digits, k=4))
    session_id = f"ATT{date_str}{random_suffix}"
    
    start_time = now.strftime("%Y-%m-%dT%H:%M:%S")
    expiry_time = (now + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%S")
    
    qr_data = {
        "session_id": session_id,
        "subject": slot['subject'],
        "branch": slot['branch'],
        "semester": int(slot['semester']),
        "teacher": session['user_id'],
        "created_at": start_time
    }
    qr_json = json.dumps(qr_data)
    
    import qrcode
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(qr_json)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    
    qrcodes_dir = os.path.join('static', 'uploads', 'qrcodes')
    os.makedirs(qrcodes_dir, exist_ok=True)
    
    qr_filename = f"{session_id}.png"
    qr_filepath = os.path.join(qrcodes_dir, qr_filename)
    img.save(qr_filepath)
    qr_code_url = f"/static/uploads/qrcodes/{qr_filename}"
    
    cur.execute("""
        INSERT INTO attendance_sessions (session_id, teacher_id, subject, branch, semester, class_token, qr_code, start_time, expiry_time, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
    """, (session_id, session['user_id'], slot['subject'], slot['branch'], int(slot['semester']), token, qr_code_url, start_time, expiry_time))
    
    conn.commit()
    conn.close()
    
    flash("Attendance session started successfully!", "success")
    return redirect(url_for('dashboard.teacher'))

@attendance_bp.route("/attendance/stop/<session_id>", methods=["POST", "GET"])
@login_required
@role_required(['admin', 'teacher'])
def stop_attendance(session_id):
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Mark status as stopped
    cur.execute("UPDATE attendance_sessions SET status='stopped' WHERE session_id=? AND teacher_id=?", (session_id, session['user_id']))
    conn.commit()
    
    # Remove file
    cur.execute("SELECT qr_code FROM attendance_sessions WHERE session_id=?", (session_id,))
    row = cur.fetchone()
    if row:
        qr_code_path = row['qr_code'].lstrip('/')
        if os.path.exists(qr_code_path):
            try:
                os.remove(qr_code_path)
            except Exception as e:
                print(f"Error removing QR code file: {e}")
                
    conn.close()
    flash("Attendance session stopped manually.", "info")
    return redirect(url_for('dashboard.teacher'))

@attendance_bp.route("/attendance/session/<session_id>/stats")
@login_required
def session_stats(session_id):
    conn = get_db_connection()
    cur = conn.cursor()
    
    cur.execute("SELECT expiry_time, status FROM attendance_sessions WHERE session_id=?", (session_id,))
    sess = cur.fetchone()
    
    if not sess:
        conn.close()
        return {"error": "Session not found"}, 404
        
    expiry = datetime.strptime(sess['expiry_time'], "%Y-%m-%dT%H:%M:%S")
    expired = datetime.now() > expiry or sess['status'] != 'active'
    
    cur.execute("SELECT COUNT(*) FROM attendance WHERE session_id=? AND status='Present'", (session_id,))
    present_count = cur.fetchone()[0] or 0
    
    conn.close()
    return {
        "present_count": present_count,
        "expired": expired
    }

@attendance_bp.route("/student/scan_attendance")
@login_required
@role_required('student')
def scan_attendance_page():
    conn = get_db_connection()
    cur = conn.cursor()
    
    cur.execute("SELECT branch, semester FROM students WHERE reg=?", (session['user_id'],))
    student = cur.fetchone()
    
    active_sessions = []
    if student:
        current_time_str = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
        cur.execute("""
            SELECT s.*, t.name as teacher_name 
            FROM attendance_sessions s
            LEFT JOIN teachers t ON s.teacher_id = t.username
            WHERE s.branch=? AND s.semester=? AND s.status='active' AND s.expiry_time > ?
        """, (student['branch'], student['semester'], current_time_str))
        active_sessions = cur.fetchall()
        
    conn.close()
    return render_template("student_scan_attendance.html", active_sessions=active_sessions)

@attendance_bp.route("/attendance/scan/<session_id>")
@login_required
@role_required('student')
def scan_attendance_confirm(session_id):
    conn = get_db_connection()
    cur = conn.cursor()
    
    cur.execute("""
        SELECT s.*, t.name as teacher_name 
        FROM attendance_sessions s
        LEFT JOIN teachers t ON s.teacher_id = t.username
        WHERE s.session_id=?
    """, (session_id,))
    sess = cur.fetchone()
    
    if not sess:
        conn.close()
        flash("Invalid attendance session.", "error")
        return redirect(url_for('dashboard.student', reg=session['user_id']))
        
    cur.execute("SELECT branch, semester FROM students WHERE reg=?", (session['user_id'],))
    student = cur.fetchone()
    
    if not student:
        conn.close()
        flash("Student profile not found.", "error")
        return redirect(url_for('auth.login'))
        
    if student['branch'] != sess['branch']:
        conn.close()
        flash(f"You belong to {student['branch']} branch, but this class is for {sess['branch']} branch.", "error")
        return redirect(url_for('dashboard.student', reg=session['user_id']))
        
    if int(student['semester']) != int(sess['semester']):
        conn.close()
        flash(f"You are in semester {student['semester']}, but this class is for semester {sess['semester']}.", "error")
        return redirect(url_for('dashboard.student', reg=session['user_id']))
        
    if sess['status'] != 'active':
        conn.close()
        flash("This attendance session is no longer active.", "error")
        return redirect(url_for('dashboard.student', reg=session['user_id']))
        
    expiry = datetime.strptime(sess['expiry_time'], "%Y-%m-%dT%H:%M:%S")
    now = datetime.now()
    if now > expiry:
        conn.close()
        flash("This attendance session has expired.", "error")
        return redirect(url_for('dashboard.student', reg=session['user_id']))
        
    cur.execute("SELECT id FROM attendance WHERE reg=? AND session_id=?", (session['user_id'], session_id))
    already_marked = cur.fetchone()
    if already_marked:
        conn.close()
        flash("You have already marked attendance for this session.", "info")
        return redirect(url_for('dashboard.student', reg=session['user_id']))
        
    remaining_seconds = max(0, int((expiry - now).total_seconds()))
    
    conn.close()
    return render_template("attendance_confirm.html", 
                           session_id=session_id,
                           subject=sess['subject'],
                           teacher_name=sess['teacher_name'] or sess['teacher_id'],
                           branch=sess['branch'],
                           semester=sess['semester'],
                           remaining_seconds=remaining_seconds)

@attendance_bp.route("/attendance/submit_qr_attendance", methods=["POST"])
@login_required
@role_required('student')
def submit_qr_attendance():
    session_id = request.form.get("session_id")
    token_input = request.form.get("token")
    
    if not token_input:
        flash("Invalid submission data. Token is required.", "error")
        return redirect(url_for('dashboard.student', reg=session['user_id']))
        
    token_input = token_input.strip()
    
    conn = get_db_connection()
    cur = conn.cursor()
    
    if not session_id:
        cur.execute("SELECT branch, semester FROM students WHERE reg=?", (session['user_id'],))
        student = cur.fetchone()
        if not student:
            conn.close()
            flash("Student profile not found.", "error")
            return redirect(url_for('auth.login'))
            
        current_time_str = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
        cur.execute("""
            SELECT * FROM attendance_sessions 
            WHERE branch=? AND semester=? AND class_token=? AND status='active' AND expiry_time > ?
            ORDER BY start_time DESC LIMIT 1
        """, (student['branch'], student['semester'], token_input, current_time_str))
        sess = cur.fetchone()
        if not sess:
            conn.close()
            flash("Invalid or expired class token. Please try again.", "error")
            return redirect(request.referrer or url_for('dashboard.student', reg=session['user_id']))
        session_id = sess['session_id']
    else:
        cur.execute("SELECT * FROM attendance_sessions WHERE session_id=?", (session_id,))
        sess = cur.fetchone()
        if not sess:
            conn.close()
            flash("Invalid attendance session.", "error")
            return redirect(url_for('dashboard.student', reg=session['user_id']))
            
        cur.execute("SELECT * FROM students WHERE reg=?", (session['user_id'],))
        student = cur.fetchone()
        if not student:
            conn.close()
            flash("Student profile not found.", "error")
            return redirect(url_for('auth.login'))
        
    if student['branch'] != sess['branch']:
        conn.close()
        flash(f"Verification failed: Incorrect branch ({student['branch']}).", "error")
        return redirect(url_for('dashboard.student', reg=session['user_id']))
        
    if int(student['semester']) != int(sess['semester']):
        conn.close()
        flash(f"Verification failed: Incorrect semester (Sem {student['semester']}).", "error")
        return redirect(url_for('dashboard.student', reg=session['user_id']))
        
    if sess['status'] != 'active':
        conn.close()
        flash("Verification failed: Session is not active.", "error")
        return redirect(url_for('dashboard.student', reg=session['user_id']))
        
    if sess['class_token'] != token_input:
        conn.close()
        flash("Invalid 6-digit class token. Please try again.", "error")
        return redirect(url_for('attendance.scan_attendance_confirm', session_id=session_id))
        
    start = datetime.strptime(sess['start_time'], "%Y-%m-%dT%H:%M:%S")
    expiry = datetime.strptime(sess['expiry_time'], "%Y-%m-%dT%H:%M:%S")
    now = datetime.now()
    if now < start or now > expiry:
        conn.close()
        flash("Verification failed: Session has expired.", "error")
        return redirect(url_for('dashboard.student', reg=session['user_id']))
        
    cur.execute("SELECT id FROM attendance WHERE reg=? AND session_id=?", (session['user_id'], session_id))
    already_marked = cur.fetchone()
    if already_marked:
        conn.close()
        flash("You have already marked attendance for this session.", "info")
        return redirect(url_for('dashboard.student', reg=session['user_id']))
        
    date = now.strftime("%Y-%m-%d")
    try:
        cur.execute("SELECT id FROM timetable WHERE branch=? AND semester=? AND subject=? LIMIT 1", 
                    (sess['branch'], sess['semester'], sess['subject']))
        timetable_slot = cur.fetchone()
        class_id = timetable_slot['id'] if timetable_slot else None
        
        cur.execute("""
            INSERT INTO attendance (reg, date, status, class_id, subject, session_id)
            VALUES (?, ?, 'Present', ?, ?, ?)
        """, (session['user_id'], date, class_id, sess['subject'], session_id))
        
        conn.commit()
        conn.close()
        flash(f"Attendance for '{sess['subject']}' marked successfully!", "success")
    except Exception as e:
        conn.close()
        flash(f"Database error: {str(e)}", "error")
        
    return redirect(url_for('dashboard.student', reg=session['user_id']))

