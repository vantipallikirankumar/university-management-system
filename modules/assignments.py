from flask import Blueprint, render_template, request, redirect, session, flash, url_for, current_app
from werkzeug.utils import secure_filename
from modules.db import get_db_connection, login_required, role_required, SUBJECTS, BRANCHES, allowed_file
import os
from datetime import datetime

assignments_bp = Blueprint('assignments', __name__)

@assignments_bp.route("/materials")
@login_required
def materials():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM materials ORDER BY date DESC")
    materials_data = cur.fetchall()
    conn.close()
    return render_template("materials.html", materials=materials_data, subjects=SUBJECTS)

@assignments_bp.route("/upload_material", methods=["POST"])
@login_required
@role_required(['admin', 'teacher'])
def upload_material():
    if 'file' not in request.files:
        flash("No file part", "error")
        return redirect(url_for('assignments.materials'))
        
    file = request.files['file']
    if file.filename == '':
        flash("No selected file", "error")
        return redirect(url_for('assignments.materials'))
        
        
    if file:
        if not allowed_file(file.filename, 'document'):
            flash("Invalid file format. Only standard documents, sheets, presentations, archives, or CSV files are allowed.", "error")
            return redirect(url_for('assignments.materials'))
            
        filename = secure_filename(file.filename)
        save_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'materials', filename)
        file.save(save_path)
        
        subject = request.form.get("subject")
        title = request.form.get("title")
        material_type = request.form.get("type", "document")
        upload_date = datetime.now().strftime("%Y-%m-%d")
        
        file_url = f"/static/uploads/materials/{filename}"
        
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO materials (subject, title, file_path, type, uploaded_by, date)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (subject, title, file_url, material_type, session['user_id'], upload_date))
        conn.commit()
        conn.close()
        
        flash("Material uploaded successfully!", "success")
        
    return redirect(url_for('assignments.materials'))

@assignments_bp.route("/assignments")
@login_required
def assignments_page():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM assignments ORDER BY deadline ASC")
    assignments_data = [dict(row) for row in cur.fetchall()]
    
    # If student, fetch their submissions
    if session.get('role') == 'student':
        cur.execute("SELECT * FROM assignment_submissions WHERE student_reg=?", (session['user_id'],))
        submissions = cur.fetchall()
        sub_dict = {sub['assignment_id']: dict(sub) for sub in submissions}
        for assign in assignments_data:
            assign['submission'] = sub_dict.get(assign['id'])
            
    # If admin, fetch count of submissions
    if session.get('role') == 'admin':
        cur.execute("SELECT assignment_id, COUNT(*) as count FROM assignment_submissions GROUP BY assignment_id")
        counts = cur.fetchall()
        count_dict = {c['assignment_id']: c['count'] for c in counts}
        for assign in assignments_data:
            assign['sub_count'] = count_dict.get(assign['id'], 0)
            
    conn.close()
    return render_template("assignments.html", assignments=assignments_data, subjects=SUBJECTS)

@assignments_bp.route("/submit_assignment", methods=["POST"])
@login_required
@role_required('student')
def submit_assignment():
    assignment_id = request.form.get("assignment_id")
    if 'file' not in request.files:
        flash("No file part", "error")
        return redirect(url_for('assignments.assignments_page'))
        
    file = request.files['file']
    if file.filename == '':
        flash("No selected file", "error")
        return redirect(url_for('assignments.assignments_page'))
        
    if file:
        if not allowed_file(file.filename, 'document'):
            flash("Invalid file format. Only standard documents, sheets, presentations, archives, or CSV files are allowed.", "error")
            return redirect(url_for('assignments.assignments_page'))
            
        filename = secure_filename(file.filename)
        # Create student specific folder or append reg number
        safe_filename = f"{session['user_id']}_{filename}"
        
        # Ensure submissions folder exists
        sub_dir = os.path.join(current_app.config['UPLOAD_FOLDER'], 'submissions')
        os.makedirs(sub_dir, exist_ok=True)
        
        save_path = os.path.join(sub_dir, safe_filename)
        file.save(save_path)
        
        file_url = f"/static/uploads/submissions/{safe_filename}"
        submit_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        conn = get_db_connection()
        cur = conn.cursor()
        
        # Check if already submitted, if so update, else insert
        cur.execute("SELECT id FROM assignment_submissions WHERE assignment_id=? AND student_reg=?", 
                    (assignment_id, session['user_id']))
        existing = cur.fetchone()
        
        if existing:
            cur.execute("""
                UPDATE assignment_submissions 
                SET file_path=?, submitted_at=? 
                WHERE id=?
            """, (file_url, submit_date, existing['id']))
            flash("Assignment submission updated!", "success")
        else:
            cur.execute("""
                INSERT INTO assignment_submissions (assignment_id, student_reg, file_path, submitted_at)
                VALUES (?, ?, ?, ?)
            """, (assignment_id, session['user_id'], file_url, submit_date))
            flash("Assignment submitted successfully!", "success")
            
        conn.commit()
        conn.close()
        
    return redirect(url_for('assignments.assignments_page'))

@assignments_bp.route("/create_assignment", methods=["POST"])
@login_required
@role_required(['admin', 'teacher'])
def create_assignment():
    subject = request.form.get("subject")
    title = request.form.get("title")
    deadline = request.form.get("deadline")
    
    file_url = None
    if 'file' in request.files:
        file = request.files['file']
        if file.filename != '':
            if not allowed_file(file.filename, 'document'):
                flash("Invalid file format. Only standard documents, sheets, presentations, archives, or CSV files are allowed.", "error")
                return redirect(url_for('assignments.assignments_page'))
            filename = secure_filename(file.filename)
            save_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'assignments', filename)
            file.save(save_path)
            file_url = f"/static/uploads/assignments/{filename}"
            
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO assignments (subject, title, deadline, file_path)
        VALUES (?, ?, ?, ?)
    """, (subject, title, deadline, file_url))
    conn.commit()
    conn.close()
    
    flash("Assignment created successfully!", "success")
    return redirect(url_for('assignments.assignments_page'))

@assignments_bp.route("/view_submissions/<int:assignment_id>")
@login_required
@role_required(['admin', 'teacher'])
def view_submissions(assignment_id):
    conn = get_db_connection()
    cur = conn.cursor()
    # Get Assignment info
    cur.execute("SELECT * FROM assignments WHERE id=?", (assignment_id,))
    assignment = cur.fetchone()
    
    # Get all submissions joined with student info
    cur.execute("""
        SELECT a.*, s.name, s.branch, s.semester 
        FROM assignment_submissions a
        JOIN students s ON a.student_reg = s.reg
        WHERE a.assignment_id = ?
        ORDER BY a.submitted_at DESC
    """, (assignment_id,))
    submissions = cur.fetchall()
    
    conn.close()
    
    if not assignment:
        flash("Assignment not found.", "error")
        return redirect(url_for('assignments.assignments_page'))
        
    return render_template("view_submissions.html", assignment=assignment, submissions=submissions, subjects=SUBJECTS)

