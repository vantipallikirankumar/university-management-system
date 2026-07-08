from flask import Blueprint, render_template, request, session, redirect, flash, url_for
from modules.db import get_db_connection, login_required, role_required, SUBJECTS, BRANCHES, CURRICULUM
from datetime import datetime

exam_bp = Blueprint('exam', __name__)

@exam_bp.route("/examination")
@login_required
def examination():
    conn = get_db_connection()
    cur = conn.cursor()
    
    student = None
    schedules = []
    results = []
    
    # Filtering parameters
    view_branch = request.args.get("view_branch")
    view_semester = request.args.get("view_semester")
    
    if session['role'] == 'student':
        cur.execute("SELECT * FROM students WHERE reg=?", (session['user_id'],))
        student = cur.fetchone()
        
        if student:
            # Default filters to student's current branch/sem if not specified
            if not view_branch: view_branch = student['branch']
            if not view_semester: view_semester = str(student['semester'])
            
            cur.execute("SELECT * FROM exam_schedules WHERE branch=? AND semester=? ORDER BY exam_date ASC", 
                        (student['branch'], student['semester']))
            schedules = cur.fetchall()
            
            # Filtered results
            cur.execute("SELECT * FROM exam_results WHERE student_reg=? AND branch=? AND semester=?", 
                        (session['user_id'], view_branch, view_semester))
            results = cur.fetchall()
            
    elif session['role'] == 'admin':
        # Default filters for admin if not specified (showing all if none)
        # Admin can view all schedules
        cur.execute("SELECT * FROM exam_schedules ORDER BY exam_date ASC, start_time ASC")
        schedules = cur.fetchall()
        
        # Admin can view all results or filtered ones
        query = "SELECT * FROM exam_results WHERE 1=1"
        params = []
        if view_branch:
            query += " AND branch=?"
            params.append(view_branch)
        if view_semester:
            query += " AND semester=?"
            params.append(view_semester)
        
        query += " ORDER BY id DESC"
        cur.execute(query, params)
        results = cur.fetchall()
        
    # Calculate Summary Stats for the filtered results
    summary = {
        'total_marks': 0,
        'obtained_marks': 0,
        'avg': 0,
        'grade': 'N/A',
        'cgpa': 0.0
    }
    
    if results:
        total_obtained = sum(r['marks_obtained'] for r in results)
        total_possible = sum(r['total_marks'] for r in results)
        if total_possible > 0:
            summary['total_marks'] = total_possible
            summary['obtained_marks'] = total_obtained
            summary['avg'] = (total_obtained / total_possible) * 100
            
            # Simple Grade Calculation for the set
            if summary['avg'] >= 75: summary['grade'] = 'A'
            elif summary['avg'] >= 60: summary['grade'] = 'B'
            elif summary['avg'] >= 40: summary['grade'] = 'C'
            else: summary['grade'] = 'Fail'
            
            # Mock CGPA: Avg / 10
            summary['cgpa'] = round(summary['avg'] / 10.0, 2)

    conn.close()
    
    return render_template("examination.html", 
                           student=student, 
                           schedules=schedules, 
                           results=results,
                           subjects=SUBJECTS,
                           branches=BRANCHES,
                           view_branch=view_branch,
                           view_semester=view_semester,
                           summary=summary)

@exam_bp.route("/add_exam_schedule", methods=["POST"])
@login_required
@role_required(['admin', 'teacher'])
def add_exam_schedule():
    branch = request.form.get("branch")
    semester = request.form.get("semester")
    subject = request.form.get("subject")
    exam_date = request.form.get("exam_date")
    start_time = request.form.get("start_time")
    end_time = request.form.get("end_time")
    room = request.form.get("room")
    
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO exam_schedules (branch, semester, subject, exam_date, start_time, end_time, room)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (branch, semester, subject, exam_date, start_time, end_time, room))
    conn.commit()
    conn.close()
    
    flash("Exam schedule added successfully!", "success")
    return redirect(url_for('exam.examination', tab='schedules'))

@exam_bp.route("/delete_exam_schedule/<int:id>")
@login_required
@role_required(['admin'])
def delete_exam_schedule(id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM exam_schedules WHERE id=?", (id,))
    conn.commit()
    conn.close()
    flash("Exam schedule deleted successfully!", "success")
    return redirect(url_for('exam.examination', tab='schedules'))

@exam_bp.route("/add_exam_result", methods=["POST"])
@login_required
@role_required(['admin', 'teacher'])
def add_exam_result():
    student_reg = request.form.get("student_reg")
    subject = request.form.get("subject")
    marks_obtained = int(request.form.get("marks_obtained", 0))
    total_marks = int(request.form.get("total_marks", 100))
    remarks = request.form.get("remarks", "")
    
    # New fields
    branch = request.form.get("branch")
    semester = request.form.get("semester")
    
    conn = get_db_connection()
    cur = conn.cursor()
    
    # If branch/semester not provided, fetch from student profile
    if not branch or not semester:
        cur.execute("SELECT branch, semester FROM students WHERE reg=?", (student_reg,))
        s_info = cur.fetchone()
        if s_info:
            branch = branch or s_info['branch']
            semester = semester or s_info['semester']
    
    percentage = (marks_obtained / total_marks) * 100
    if percentage >= 75:
        grade = "A"
    elif percentage >= 60:
        grade = "B"
    elif percentage >= 40:
        grade = "C"
    else:
        grade = "Fail"
    
    # Check if a result already exists for this subject/student/branch/sem
    cur.execute("SELECT id FROM exam_results WHERE student_reg=? AND subject=? AND branch=? AND semester=?", 
                (student_reg, subject, branch, semester))
    existing = cur.fetchone()
    
    if existing:
        cur.execute("""
            UPDATE exam_results 
            SET marks_obtained=?, total_marks=?, grade=?, remarks=? 
            WHERE id=?
        """, (marks_obtained, total_marks, grade, remarks, existing['id']))
        flash("Exam result updated successfully!", "success")
    else:
        cur.execute("""
            INSERT INTO exam_results (student_reg, branch, semester, subject, marks_obtained, total_marks, grade, remarks)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (student_reg, branch, semester, subject, marks_obtained, total_marks, grade, remarks))
        flash("Exam result added successfully!", "success")
        
    # Sync with students table for overall grade display (ONLY IF it's their current semester)
    cur.execute("SELECT branch, semester FROM students WHERE reg=?", (student_reg,))
    curr_student = cur.fetchone()
    
    if curr_student and curr_student['branch'] == branch and str(curr_student['semester']) == str(semester):
        if subject in ["m1", "m2", "m3", "m4", "m5"]:
            cur.execute(f"UPDATE students SET {subject}=? WHERE reg=?", (marks_obtained, student_reg))
            
            cur.execute("SELECT m1, m2, m3, m4, m5 FROM students WHERE reg=?", (student_reg,))
            s_row = cur.fetchone()
            if s_row:
                total_sum = (s_row['m1'] or 0) + (s_row['m2'] or 0) + (s_row['m3'] or 0) + (s_row['m4'] or 0) + (s_row['m5'] or 0)
                total = total_sum
                avg = total / 5.0
                
                if avg >= 75: s_grade = "A"
                elif avg >= 60: s_grade = "B"
                elif avg >= 40: s_grade = "C"
                else: s_grade = "Fail"
                    
                cur.execute("UPDATE students SET total=?, avg=?, grade=? WHERE reg=?", 
                            (total, avg, s_grade, student_reg))
        
    conn.commit()
    conn.close()
    
    return redirect(url_for('exam.examination', tab='results'))

@exam_bp.route("/admit_card/<reg>")
@login_required
def view_admit_card(reg):
    # Check permissions
    if session['role'] == 'student' and session['user_id'] != reg:
        flash("Unauthorized access to admit card.", "error")
        return redirect(url_for('exam.examination', tab='schedules'))
        
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Get student info
    cur.execute("SELECT * FROM students WHERE reg=?", (reg,))
    student = cur.fetchone()
    
    if not student:
        conn.close()
        flash("Student record not found.", "error")
        return redirect(url_for('exam.examination', tab='schedules'))
        
    # Get exam schedules for their branch and semester
    cur.execute("""
        SELECT * FROM exam_schedules 
        WHERE branch=? AND semester=? 
        ORDER BY exam_date ASC, start_time ASC
    """, (student['branch'], student['semester']))
    schedules = cur.fetchall()
    conn.close()
    
    return render_template("admit_card.html", 
                           student=student, 
                           schedules=schedules, 
                           subjects=SUBJECTS)

@exam_bp.route("/admit_card_receipt/<reg>")
@login_required
def admit_card_receipt(reg):
    # Check permissions
    if session['role'] == 'student' and session['user_id'] != reg:
        flash("Unauthorized access to admit card receipt.", "error")
        return redirect(url_for('exam.examination', tab='schedules'))
        
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Get student info
    cur.execute("SELECT * FROM students WHERE reg=?", (reg,))
    student = cur.fetchone()
    
    if not student:
        conn.close()
        flash("Student record not found.", "error")
        return redirect(url_for('exam.examination', tab='schedules'))
        
    # Get exam count for the receipt
    cur.execute("SELECT count(*) as count FROM exam_schedules WHERE branch=? AND semester=?", 
                (student['branch'], student['semester']))
    exam_count = cur.fetchone()['count']
    conn.close()
    
    # Mock receipt data
    receipt_data = {
        'transaction_id': f"ADM-{student['reg']}-2026",
        'issue_date': datetime.now().strftime("%Y-%m-%d %H:%M"),
        'exam_count': exam_count
    }
    
    return render_template("admit_card_receipt.html", 
                           student=student, 
                           receipt=receipt_data)

@exam_bp.route("/get_subjects")
@login_required
def get_subjects():
    branch = request.args.get("branch")
    semester = request.args.get("semester")
    
    if not branch or not semester:
        return {"subjects": []}
    
    try:
        semester = int(semester)
        subjects = CURRICULUM.get(branch, {}).get(semester, [])
        return {"subjects": subjects}
    except ValueError:
        return {"subjects": []}
