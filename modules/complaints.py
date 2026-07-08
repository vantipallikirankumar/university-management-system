from flask import Blueprint, render_template, request, session, redirect, flash, url_for
from modules.db import get_db_connection, login_required, role_required
from datetime import datetime

complaints_bp = Blueprint('complaints', __name__)

@complaints_bp.route("/complaints")
@login_required
def complaints():
    conn = get_db_connection()
    cur = conn.cursor()
    
    complaints_data = []
    
    if session['role'] == 'student':
        cur.execute("SELECT * FROM complaints WHERE student_reg=? ORDER BY date DESC", (session['user_id'],))
        complaints_data = cur.fetchall()
    elif session['role'] == 'admin':
        cur.execute("""
            SELECT c.*, s.name, s.branch, s.semester 
            FROM complaints c
            JOIN students s ON c.student_reg = s.reg
            ORDER BY CASE WHEN c.status = 'Pending' THEN 0 ELSE 1 END, c.date DESC
        """)
        complaints_data = cur.fetchall()
        
    conn.close()
    return render_template("complaints.html", complaints=complaints_data)

@complaints_bp.route("/submit_complaint", methods=["POST"])
@login_required
@role_required('student')
def submit_complaint():
    subject = request.form.get("subject")
    description = request.form.get("description")
    submit_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO complaints (student_reg, subject, description, status, date)
        VALUES (?, ?, ?, 'Pending', ?)
    """, (session['user_id'], subject, description, submit_date))
    conn.commit()
    conn.close()
    
    flash("Complaint submitted successfully! We will look into it shortly.", "success")
    return redirect(url_for('complaints.complaints'))

@complaints_bp.route("/update_complaint", methods=["POST"])
@login_required
@role_required('admin')
def update_complaint():
    complaint_id = request.form.get("complaint_id")
    status = request.form.get("status")
    
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("UPDATE complaints SET status=? WHERE id=?", (status, complaint_id))
    conn.commit()
    conn.close()
    
    flash("Complaint status updated.", "success")
    return redirect(url_for('complaints.complaints'))
