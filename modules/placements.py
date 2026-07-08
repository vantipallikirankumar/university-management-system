# pyrefly: ignore [missing-import]
from flask import Blueprint, render_template, request, session, redirect, flash, url_for, Response
from modules.db import get_db_connection, login_required, role_required, SUBJECTS, BRANCHES
import io
import csv
from datetime import datetime

placements_bp = Blueprint('placements', __name__)

@placements_bp.route("/placements")
@login_required
def placements():
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Base query for placements
    cur.execute("SELECT * FROM placements ORDER BY posted_at DESC")
    jobs_rows = cur.fetchall()
    jobs = [dict(row) for row in jobs_rows]
    
    # If admin/teacher, get application counts and lists
    if session['role'] in ['admin', 'teacher']:
        for job in jobs:
            cur.execute("""
                SELECT s.name, s.reg, s.branch, s.semester, a.applied_at
                FROM placement_applications a
                JOIN students s ON a.student_reg = s.reg
                WHERE a.placement_id = ?
                ORDER BY a.applied_at DESC
            """, (job['id'],))
            job['applicants'] = [dict(r) for r in cur.fetchall()]
            job['applicant_count'] = len(job['applicants'])
            
    # If student, check which they've applied to
    if session['role'] == 'student':
        cur.execute("SELECT placement_id FROM placement_applications WHERE student_reg=?", 
                    (session['user_id'],))
        applied_ids = [r['placement_id'] for r in cur.fetchall()]
        for job in jobs:
            job['is_applied'] = job['id'] in applied_ids
            
    conn.close()
    return render_template("placements.html", jobs=jobs)

@placements_bp.route("/apply_placement/<int:job_id>", methods=["POST"])
@login_required
@role_required('student')
def apply_placement(job_id):
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Check if already applied
    cur.execute("SELECT id FROM placement_applications WHERE student_reg=? AND placement_id=?", 
                (session['user_id'], job_id))
    if cur.fetchone():
        conn.close()
        flash("You have already applied for this position.", "info")
        return redirect(url_for('placements.placements'))
        
    applied_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute("""
        INSERT INTO placement_applications (student_reg, placement_id, applied_at)
        VALUES (?, ?, ?)
    """, (session['user_id'], job_id, applied_at))
    conn.commit()
    conn.close()
    
    flash("Successfully applied for the placement!", "success")
    return redirect(url_for('placements.placements'))

@placements_bp.route("/add_placement", methods=["POST"])
@login_required
@role_required('admin')
def add_placement():
    company_name = request.form.get("company_name")
    job_title = request.form.get("job_title")
    description = request.form.get("description")
    eligibility = request.form.get("eligibility")
    deadline = request.form.get("deadline")
    posted_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO placements (company_name, job_title, description, eligibility, deadline, posted_at)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (company_name, job_title, description, eligibility, deadline, posted_at))
    conn.commit()
    conn.close()
    
    flash("Placement opportunity posted successfully!", "success")
    return redirect(url_for('placements.placements'))

@placements_bp.route("/export_applicants/<int:job_id>")
@login_required
@role_required(['admin', 'teacher'])
def export_applicants(job_id):
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Get job info
    cur.execute("SELECT company_name, job_title FROM placements WHERE id=?", (job_id,))
    job = cur.fetchone()
    if not job:
        conn.close()
        flash("Job not found.", "error")
        return redirect(url_for('placements.placements'))
        
    # Get applicants
    cur.execute("""
        SELECT s.name, s.reg, s.branch, s.semester, s.email, s.phone, a.applied_at
        FROM placement_applications a
        JOIN students s ON a.student_reg = s.reg
        WHERE a.placement_id = ?
        ORDER BY a.applied_at DESC
    """, (job_id,))
    applicants = cur.fetchall()
    conn.close()
    
    # Generate CSV
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Student Name', 'Registration ID', 'Branch', 'Semester', 'Email', 'Phone', 'Applied At'])
    
    for app in applicants:
        writer.writerow([app['name'], app['reg'], app['branch'], app['semester'], app['email'], app['phone'], app['applied_at']])
        
    output.seek(0)
    filename = f"Applicants_{job['company_name'].replace(' ', '_')}_{job['job_title'].replace(' ', '_')}.csv"
    
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-disposition": f"attachment; filename={filename}"}
    )

@placements_bp.route("/student_cv/<reg>")
@login_required
@role_required(['admin', 'teacher'])
def student_cv(reg):
    conn = get_db_connection()
    cur = conn.cursor()
    
    cur.execute("SELECT * FROM students WHERE reg=?", (reg,))
    student = cur.fetchone()
    
    if not student:
        conn.close()
        flash("Student record not found.", "error")
        return redirect(url_for('placements.placements'))
        
    # Get exam results for their "Academic Records" section
    cur.execute("SELECT * FROM exam_results WHERE student_reg=? ORDER BY semester DESC, subject ASC", (reg,))
    results = cur.fetchall()
    conn.close()
    
    return render_template("student_cv.html", 
                           student=student, 
                           results=results, 
                           subjects=SUBJECTS, 
                           branches=BRANCHES)
