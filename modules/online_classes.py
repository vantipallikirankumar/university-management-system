from flask import Blueprint, render_template, request, redirect, session, flash, url_for
from modules.db import get_db_connection, login_required, role_required, BRANCHES, SUBJECTS, CURRICULUM
from datetime import datetime

online_classes_bp = Blueprint('online_classes', __name__)

@online_classes_bp.route("/online-classes")
@login_required
def online_classes_page():
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Base query
    query = "SELECT * FROM online_classes "
    params = []
    
    role = session.get('role')
    
    if role == 'student':
        # Find student's branch and semester
        cur.execute("SELECT branch, semester FROM students WHERE reg = ?", (session.get('user_id'),))
        student = cur.fetchone()
        if student:
            query += "WHERE (target_branch = ? OR target_branch = 'All') AND (target_semester = ? OR target_semester = 0) "
            params.extend([student['branch'], student['semester']])
    elif role == 'teacher':
        query += "WHERE teacher_id = ? "
        params.append(session.get('user_id'))
    # Admin sees all
    
    query += "ORDER BY class_date ASC, class_time ASC"
    
    cur.execute(query, params)
    classes = [dict(row) for row in cur.fetchall()]
    conn.close()
    
    return render_template("online_classes.html", classes=classes, branches=BRANCHES, subjects=SUBJECTS, curriculum=CURRICULUM)

@online_classes_bp.route("/online-classes/create", methods=["POST"])
@login_required
@role_required(['admin', 'teacher'])
def create_class():
    title = request.form.get("title")
    subject = request.form.get("subject")
    platform = request.form.get("platform")
    link = request.form.get("link")
    class_date = request.form.get("class_date")
    class_time = request.form.get("class_time")
    target_branch = request.form.get("target_branch")
    target_semester = request.form.get("target_semester", 0)
    
    teacher_id = session.get('user_id')
    teacher_name = session.get('name') or "Unknown"
    
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO online_classes 
        (title, subject, teacher_id, teacher_name, platform, link, class_date, class_time, target_branch, target_semester, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (title, subject, teacher_id, teacher_name, platform, link, class_date, class_time, target_branch, target_semester, created_at))
    conn.commit()
    conn.close()
    
    flash("Online class scheduled successfully!", "success")
    return redirect(url_for('online_classes.online_classes_page'))

@online_classes_bp.route("/online-classes/delete/<int:class_id>", methods=["POST"])
@login_required
@role_required(['admin', 'teacher'])
def delete_class(class_id):
    conn = get_db_connection()
    cur = conn.cursor()
    
    if session.get('role') == 'teacher':
        cur.execute("DELETE FROM online_classes WHERE id = ? AND teacher_id = ?", (class_id, session.get('user_id')))
    else:
        cur.execute("DELETE FROM online_classes WHERE id = ?", (class_id,))
        
    conn.commit()
    conn.close()
    
    flash("Online class deleted.", "success")
    return redirect(url_for('online_classes.online_classes_page'))
