from flask import Blueprint, render_template, request, redirect, session, flash, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from modules.db import get_db_connection, RECOVERY_CODE, login_required, role_required, OTP_STORE, allowed_file, get_setting, log_alert
import random
import time

auth_bp = Blueprint('auth', __name__)

@auth_bp.route("/")
def index():
    if 'user_id' in session and 'role' in session:
        if session['role'] == 'admin':
            return redirect(url_for('dashboard.admin'))
        elif session['role'] == 'teacher':
            return redirect(url_for('dashboard.teacher'))
        elif session['role'] == 'student':
            return redirect(url_for('dashboard.student', reg=session['user_id']))
        elif session['role'] == 'parent':
            return redirect(url_for('dashboard.parent', username=session['user_id']))

    # Fetch dynamic stats for landing page
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        
        cur.execute("SELECT COUNT(*) FROM students")
        student_count = cur.fetchone()[0] or 0
        
        cur.execute("SELECT COUNT(*) FROM teachers")
        faculty_count = cur.fetchone()[0] or 0
        
        cur.execute("SELECT COUNT(*) FROM placements")
        placement_count = cur.fetchone()[0] or 0
        
        # Fetch announcements
        cur.execute("SELECT * FROM announcements ORDER BY date DESC LIMIT 4")
        announcements = [dict(row) for row in cur.fetchall()]
        
        conn.close()
    except Exception:
        student_count, faculty_count, placement_count = 10, 40, 5
        announcements = []

    return render_template("index.html", 
                           student_count=student_count, 
                           faculty_count=faculty_count, 
                           placement_count=placement_count,
                           announcements=announcements)

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if 'user_id' in session and 'role' in session:
        if session['role'] == 'admin':
            return redirect(url_for('dashboard.admin'))
        elif session['role'] == 'teacher':
            return redirect(url_for('dashboard.teacher'))
        elif session['role'] == 'student':
            return redirect(url_for('dashboard.student', reg=session['user_id']))
        elif session['role'] == 'parent':
            return redirect(url_for('dashboard.parent', username=session['user_id']))

    if request.method == "POST":
        login_type = request.form.get("role")
        user_id = request.form.get("user_id", "").strip()
        password = request.form.get("password", "")
        
        if not login_type or not user_id or not password:
            flash("All fields are required.", "error")
            return render_template("login.html")

        # Admin Login
        if login_type == "admin":
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SELECT password, profile_photo, name, login_attempts, is_locked FROM admins WHERE username=?", (user_id,))
            row = cur.fetchone()

            if row:
                max_attempts = int(get_setting('max_login_attempts', 5))
                if row['is_locked'] == 1:
                    conn.close()
                    flash("Your account is locked due to too many failed attempts. Please contact admin.", "error")
                    return render_template("login.html")

                if check_password_hash(row['password'], password):
                    cur.execute("UPDATE admins SET login_attempts = 0, is_locked = 0 WHERE username=?", (user_id,))
                    conn.commit()
                    conn.close()
                    session['user_id'] = user_id
                    session['role'] = 'admin'
                    session['name'] = row['name'] or 'Administrator'
                    session['profile_photo'] = row['profile_photo']
                    flash(f"Welcome back, Administrator {user_id}!", "success")
                    return redirect(url_for('dashboard.admin'))
                else:
                    attempts = (row['login_attempts'] or 0) + 1
                    locked = 1 if attempts >= max_attempts else 0
                    cur.execute("UPDATE admins SET login_attempts=?, is_locked=? WHERE username=?", (attempts, locked, user_id))
                    conn.commit()
                    conn.close()
                    log_alert(f"Failed Admin Login attempt: {user_id} ({attempts}/{max_attempts})", type="danger")
                    if locked:
                        log_alert(f"Admin account locked: {user_id}", type="danger")
                        flash("Your account has been locked due to too many failed attempts. Please contact admin.", "error")
                    else:
                        flash(f"Invalid administrator credentials. Attempt {attempts}/{max_attempts}", "error")
            else:
                conn.close()
                flash("Invalid administrator credentials. Please try again.", "error")

        # Teacher Login
        elif login_type == "teacher":
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SELECT password, name, profile_photo, login_attempts, is_locked FROM teachers WHERE username=?", (user_id,))
            row = cur.fetchone()

            if row:
                max_attempts = int(get_setting('max_login_attempts', 5))
                if row['is_locked'] == 1:
                    conn.close()
                    flash("Your account is locked due to too many failed attempts. Please contact admin.", "error")
                    return render_template("login.html")

                if check_password_hash(row['password'], password):
                    cur.execute("UPDATE teachers SET login_attempts = 0, is_locked = 0 WHERE username=?", (user_id,))
                    conn.commit()
                    conn.close()
                    session['user_id'] = user_id
                    session['role'] = 'teacher'
                    session['name'] = row['name'] or 'Teacher'
                    session['profile_photo'] = row['profile_photo']
                    flash(f"Welcome back, {row['name']}!", "success")
                    return redirect(url_for('dashboard.teacher'))
                else:
                    attempts = (row['login_attempts'] or 0) + 1
                    locked = 1 if attempts >= max_attempts else 0
                    cur.execute("UPDATE teachers SET login_attempts=?, is_locked=? WHERE username=?", (attempts, locked, user_id))
                    conn.commit()
                    conn.close()
                    log_alert(f"Failed Teacher Login attempt: {user_id} ({attempts}/{max_attempts})", type="warning")
                    if locked:
                        log_alert(f"Teacher account locked: {user_id}", type="danger")
                        flash("Your account has been locked due to too many failed attempts. Please contact admin.", "error")
                    else:
                        flash(f"Invalid teacher credentials. Attempt {attempts}/{max_attempts}", "error")
            else:
                conn.close()
                flash("Invalid teacher credentials. Please try again.", "error")

        # Student Login
        elif login_type == "student":
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SELECT password, profile_photo, name, login_attempts, is_locked FROM students WHERE reg=?", (user_id,))
            row = cur.fetchone()

            if row:
                max_attempts = int(get_setting('max_login_attempts', 5))
                if row['is_locked'] == 1:
                    conn.close()
                    flash("Your account is locked due to too many failed attempts. Please contact admin.", "error")
                    return render_template("login.html")

                if check_password_hash(row['password'], password):
                    cur.execute("UPDATE students SET login_attempts = 0, is_locked = 0 WHERE reg=?", (user_id,))
                    conn.commit()
                    conn.close()
                    session['user_id'] = user_id
                    session['role'] = 'student'
                    session['name'] = row['name']
                    session['profile_photo'] = row['profile_photo']
                    flash(f"Welcome back, {row['name']}!", "success")
                    return redirect(url_for('dashboard.student', reg=user_id))
                else:
                    attempts = (row['login_attempts'] or 0) + 1
                    locked = 1 if attempts >= max_attempts else 0
                    cur.execute("UPDATE students SET login_attempts=?, is_locked=? WHERE reg=?", (attempts, locked, user_id))
                    conn.commit()
                    conn.close()
                    log_alert(f"Failed Student Login: {user_id} ({attempts}/{max_attempts})", type="warning")
                    if locked:
                        log_alert(f"Student account locked: {user_id}", type="danger")
                        flash("Your account has been locked due to too many failed attempts. Please contact admin.", "error")
                    else:
                        flash(f"Incorrect password for this registration number. Attempt {attempts}/{max_attempts}", "error")
            else:
                conn.close()
                flash("No student record found with this registration number.", "error")
        
        # Parent Login
        elif login_type == "parent":
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SELECT password, login_attempts, is_locked FROM parents WHERE username=?", (user_id,))
            row = cur.fetchone()

            if row:
                max_attempts = int(get_setting('max_login_attempts', 5))
                if row['is_locked'] == 1:
                    conn.close()
                    flash("Your account is locked due to too many failed attempts. Please contact admin.", "error")
                    return render_template("login.html")

                if check_password_hash(row['password'], password):
                    cur.execute("UPDATE parents SET login_attempts = 0, is_locked = 0 WHERE username=?", (user_id,))
                    conn.commit()
                    conn.close()
                    session['user_id'] = user_id
                    session['role'] = 'parent'
                    session['name'] = f"Parent ({user_id})"
                    session['profile_photo'] = None
                    flash(f"Welcome back, Parent {user_id}!", "success")
                    return redirect(url_for('dashboard.parent', username=user_id))
                else:
                    attempts = (row['login_attempts'] or 0) + 1
                    locked = 1 if attempts >= max_attempts else 0
                    cur.execute("UPDATE parents SET login_attempts=?, is_locked=? WHERE username=?", (attempts, locked, user_id))
                    conn.commit()
                    conn.close()
                    log_alert(f"Failed Parent Login attempt: {user_id} ({attempts}/{max_attempts})", type="warning")
                    if locked:
                        log_alert(f"Parent account locked: {user_id}", type="danger")
                        flash("Your account has been locked due to too many failed attempts. Please contact admin.", "error")
                    else:
                        flash(f"Invalid parent credentials. Attempt {attempts}/{max_attempts}", "error")
            else:
                conn.close()
                flash("Invalid parent credentials. Please try again.", "error")
        else:
            flash("Please select a valid portal role.", "error")

    return render_template("login.html")

@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    error_message = None
    success_message = None

    if request.method == "POST":
        role = request.form.get("role", "student")
        
        if role == "student":
            name = request.form.get("name", "").strip()
            reg = request.form.get("reg", "").strip()
            password = request.form.get("password", "")
            
            if not name or not reg or not password:
                error_message = "All fields are required."
            else:
                conn = get_db_connection()
                cur = conn.cursor()
                cur.execute("SELECT reg FROM students WHERE reg=?", (reg,))
                if cur.fetchone():
                    error_message = "Student Registration Number already exists."
                else:
                    pw_hash = generate_password_hash(password)
                    cur.execute("""
                        INSERT INTO students 
                        (name, reg, branch, semester, m1, m2, m3, m4, m5, practical_marks, total, avg, grade, fee, exam_fee, password)
                        VALUES (?, ?, 'CSE', 1, 0, 0, 0, 0, 0, 0, 0, 0, 'N/A', 100000, 2000, ?)
                    """, (name, reg, pw_hash))
                    
                    # Auto-generate parent account
                    parent_username = f"parent_{reg}"
                    parent_pw_hash = generate_password_hash("parent123")
                    cur.execute("INSERT OR IGNORE INTO parents (username, password) VALUES (?, ?)", (parent_username, parent_pw_hash))
                    
                    conn.commit()
                    success_message = "Student successfully registered! You can now log in."
                conn.close()

        elif role == "admin":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            
            if not username or not password:
                error_message = "All fields are required."
            else:
                conn = get_db_connection()
                cur = conn.cursor()
                cur.execute("SELECT username FROM admins WHERE username=?", (username,))
                if cur.fetchone():
                    error_message = "Admin username already exists."
                else:
                    cur.execute("INSERT INTO admins (username, password) VALUES (?, ?)", (username, generate_password_hash(password)))
                    conn.commit()
                    success_message = "Admin successfully registered! You can now log in."
                conn.close()

        elif role == "teacher":
            name = request.form.get("name", "").strip()
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            
            if not name or not username or not password:
                error_message = "All fields are required."
            else:
                conn = get_db_connection()
                cur = conn.cursor()
                cur.execute("SELECT username FROM teachers WHERE username=?", (username,))
                if cur.fetchone():
                    error_message = "Teacher username already exists."
                else:
                    cur.execute("INSERT INTO teachers (name, username, password) VALUES (?, ?, ?)", (name, username, generate_password_hash(password)))
                    conn.commit()
                    success_message = "Teacher successfully registered! You can now log in."
                conn.close()
                
    return render_template("register.html", error=error_message, success=success_message)

@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for('auth.login'))

@auth_bp.route('/reset_password', methods=['POST'])
@login_required
@role_required('admin')
def reset_password():
    try:
        login_type = request.form.get('login_type', 'student')
        newpw = generate_password_hash(request.form.get('new_password', 'student123'))
        if login_type == 'student':
            reg = request.form['reg']
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute('UPDATE students SET password=? WHERE reg=?', (newpw, reg))
            conn.commit()
            conn.close()
            return ("OK", 200)
        elif login_type == 'admin':
            username = request.form['username']
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SELECT id FROM admins WHERE username=?", (username,))
            if cur.fetchone():
                cur.execute("UPDATE admins SET password=? WHERE username=?", (newpw, username))
                conn.commit()
                conn.close()
                return ("OK", 200)
            else:
                conn.close()
                return ("User not found", 404)
    except Exception as e:
        return (str(e), 500)

@auth_bp.route('/request_otp', methods=['POST'])
def request_otp():
    user_id = request.form.get('user_id', '').strip()
    role = request.form.get('role', 'student')
    
    if not user_id:
        return {"success": False, "message": "User ID is required"}, 400
        
    # Verify user exists
    conn = get_db_connection()
    cur = conn.cursor()
    if role == 'student':
        cur.execute("SELECT reg FROM students WHERE reg=?", (user_id,))
    elif role == 'admin':
        cur.execute("SELECT username FROM admins WHERE username=?", (user_id,))
    elif role == 'teacher':
        cur.execute("SELECT username FROM teachers WHERE username=?", (user_id,))
    
    user = cur.fetchone()
    conn.close()
    
    if not user:
        return {"success": False, "message": "User not found"}, 404
        
    # Generate 6-digit OTP
    otp = str(random.randint(100000, 999999))
    OTP_STORE[user_id] = {
        'otp': otp,
        'expires': time.time() + 300 # 5 minutes
    }
    
    # Print for simulation
    print(f"\n{'='*40}")
    print(f"  [SIMULATION] OTP for {role.upper()} {user_id}: {otp}")
    print(f"{'='*40}\n")
    
    return {"success": True, "message": "OTP sent successfully (Simulated)"}

@auth_bp.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    message = None
    if request.method == 'POST':
        user_id = request.form.get('user_id')
        otp_received = request.form.get('otp')
        new_password = request.form.get('new_password')
        role = request.form.get('role', 'student')

        if not user_id or not otp_received or not new_password:
            message = "All fields are required."
        else:
            # Verify OTP
            stored_data = OTP_STORE.get(user_id)
            if not stored_data or stored_data['otp'] != otp_received:
                message = "Invalid or expired OTP."
            elif time.time() > stored_data['expires']:
                message = "OTP has expired. Please request a new one."
            else:
                try:
                    conn = get_db_connection()
                    cur = conn.cursor()
                    pw_hash = generate_password_hash(new_password)
                    
                    if role == 'student':
                        cur.execute('UPDATE students SET password=? WHERE reg=?', (pw_hash, user_id))
                    elif role == 'admin':
                        cur.execute('UPDATE admins SET password=? WHERE username=?', (pw_hash, user_id))
                    elif role == 'teacher':
                        cur.execute('UPDATE teachers SET password=? WHERE username=?', (pw_hash, user_id))
                        
                    conn.commit()
                    conn.close()
                    
                    # Clear OTP after success
                    del OTP_STORE[user_id]
                    message = "Password reset successful! Please login."
                except Exception as e:
                    message = f"Error: {e}"
                    
    return render_template('forgot_password.html', message=message)

@auth_bp.route('/student_change_password', methods=['GET', 'POST'])
@login_required
@role_required('student')
def student_change_password():
    message = None
    # Enforce that the user can only change their own password
    reg = session.get('user_id')
    
    if request.method == 'POST':
        current = request.form.get('current_password')
        newpw = request.form.get('new_password')
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute('SELECT password FROM students WHERE reg=?', (reg,))
            row = cur.fetchone()
            conn.close()
            stored = row['password'] if row else None
            is_valid = check_password_hash(stored, current) if stored else False
            
            if is_valid:
                conn = get_db_connection()
                cur = conn.cursor()
                pw_hash = generate_password_hash(newpw)
                cur.execute('UPDATE students SET password=? WHERE reg=?', (pw_hash, reg))
                conn.commit()
                conn.close()
                message = 'Password changed successfully.'
            else:
                message = 'Current password incorrect.'
        except Exception as e:
            message = f'Error: {e}'
    return render_template('student_change_password.html', reg=reg, message=message)

@auth_bp.route("/update_profile_photo", methods=["POST"])
@login_required
def update_profile_photo():
    if 'photo' not in request.files:
        flash("No photo provided.", "error")
        return redirect(request.referrer or url_for('auth.login'))
        
    file = request.files['photo']
    if file.filename == '':
        flash("No file selected.", "error")
        return redirect(request.referrer or url_for('auth.login'))
        
    if file:
        if not allowed_file(file.filename, 'image'):
            flash("Invalid photo format. Only images (png, jpg, jpeg, gif, webp) are allowed.", "error")
            return redirect(request.referrer or url_for('auth.login'))
            
        from flask import current_app
        import os
        from werkzeug.utils import secure_filename
        
        filename = secure_filename(f"{session['role']}_{session['user_id']}_{file.filename}")
        upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'profile_photos')
        os.makedirs(upload_path, exist_ok=True)
        
        save_path = os.path.join(upload_path, filename)
        file.save(save_path)
        
        photo_url = f"uploads/profile_photos/{filename}"
        
        conn = get_db_connection()
        cur = conn.cursor()
        
        table = "students"
        id_col = "reg"
        if session['role'] == 'admin':
            table = "admins"
            id_col = "username"
        elif session['role'] == 'teacher':
            table = "teachers"
            id_col = "username"
            
        cur.execute(f"UPDATE {table} SET profile_photo=? WHERE {id_col}=?", (photo_url, session['user_id']))
        conn.commit()
        conn.close()
        
        session['profile_photo'] = photo_url
        flash("Profile photo updated successfully!", "success")
        
    return redirect(request.referrer or url_for('dashboard.admin'))
