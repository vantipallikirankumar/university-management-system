from flask import Blueprint, render_template, request, redirect, session, flash, url_for
from modules.db import get_db_connection, login_required, role_required, SUBJECTS, BRANCHES, CURRICULUM
from datetime import datetime

online_tests_bp = Blueprint('online_tests', __name__)

@online_tests_bp.route("/online-tests")
@login_required
def list_tests():
    conn = get_db_connection()
    cur = conn.cursor()
    
    role = session.get('role')
    
    if role == 'student':
        # Get student details
        cur.execute("SELECT branch, semester FROM students WHERE reg = ?", (session.get('user_id'),))
        student = cur.fetchone()
        
        cur.execute("""
            SELECT t.*, 
                   s.id as sub_id, s.status, s.total_marks as obtained_marks
            FROM online_tests t
            LEFT JOIN online_test_submissions s ON t.id = s.test_id AND s.student_reg = ?
            WHERE (t.target_branch = ? OR t.target_branch = 'All') AND (t.target_semester = ? OR t.target_semester = 0)
            ORDER BY t.created_at DESC
        """, (session.get('user_id'), student['branch'] if student else '', student['semester'] if student else 0))
        tests = [dict(row) for row in cur.fetchall()]
        
        # Calculate max marks for each test
        for test in tests:
            cur.execute("SELECT SUM(max_marks) as total FROM online_test_questions WHERE test_id = ?", (test['id'],))
            total = cur.fetchone()['total']
            test['total_max_marks'] = total or 0
            
    elif role == 'teacher':
        cur.execute("SELECT * FROM online_tests WHERE teacher_id = ? ORDER BY created_at DESC", (session.get('user_id'),))
        tests = [dict(row) for row in cur.fetchall()]
        for test in tests:
            cur.execute("SELECT COUNT(*) as count FROM online_test_submissions WHERE test_id = ?", (test['id'],))
            test['submission_count'] = cur.fetchone()['count']
            cur.execute("SELECT SUM(max_marks) as total FROM online_test_questions WHERE test_id = ?", (test['id'],))
            total = cur.fetchone()['total']
            test['total_max_marks'] = total or 0
    else: # Admin
        cur.execute("SELECT * FROM online_tests ORDER BY created_at DESC")
        tests = [dict(row) for row in cur.fetchall()]
        for test in tests:
            cur.execute("SELECT COUNT(*) as count FROM online_test_submissions WHERE test_id = ?", (test['id'],))
            test['submission_count'] = cur.fetchone()['count']
            cur.execute("SELECT SUM(max_marks) as total FROM online_test_questions WHERE test_id = ?", (test['id'],))
            total = cur.fetchone()['total']
            test['total_max_marks'] = total or 0
            
    conn.close()
    return render_template("online_tests.html", tests=tests, subjects=SUBJECTS, branches=BRANCHES, curriculum=CURRICULUM)

@online_tests_bp.route("/online-tests/create", methods=["POST"])
@login_required
@role_required(['admin', 'teacher'])
def create_test():
    title = request.form.get("title")
    subject = request.form.get("subject")
    target_branch = request.form.get("target_branch")
    target_semester = request.form.get("target_semester", 0)
    duration_minutes = request.form.get("duration_minutes")
    deadline = request.form.get("deadline")
    
    teacher_id = session.get('user_id')
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO online_tests (title, subject, teacher_id, target_branch, target_semester, duration_minutes, deadline, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (title, subject, teacher_id, target_branch, target_semester, duration_minutes, deadline, created_at))
    test_id = cur.lastrowid
    conn.commit()
    conn.close()
    
    flash("Online test created! You can now add questions.", "success")
    return redirect(url_for('online_tests.manage_questions', test_id=test_id))

@online_tests_bp.route("/online-tests/<int:test_id>/questions", methods=["GET", "POST"])
@login_required
@role_required(['admin', 'teacher'])
def manage_questions(test_id):
    conn = get_db_connection()
    cur = conn.cursor()
    
    if request.method == "POST":
        question_text = request.form.get("question_text")
        max_marks = request.form.get("max_marks")
        
        cur.execute("INSERT INTO online_test_questions (test_id, question_text, max_marks) VALUES (?, ?, ?)",
                    (test_id, question_text, max_marks))
        conn.commit()
        flash("Question added.", "success")
        return redirect(url_for('online_tests.manage_questions', test_id=test_id))
        
    cur.execute("SELECT * FROM online_tests WHERE id = ?", (test_id,))
    test = cur.fetchone()
    
    cur.execute("SELECT * FROM online_test_questions WHERE test_id = ?", (test_id,))
    questions = cur.fetchall()
    
    conn.close()
    return render_template("manage_test_questions.html", test=test, questions=questions)

@online_tests_bp.route("/online-tests/<int:test_id>/take", methods=["GET", "POST"])
@login_required
@role_required(['student'])
def take_test(test_id):
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Check if already submitted
    cur.execute("SELECT id FROM online_test_submissions WHERE test_id = ? AND student_reg = ?", (test_id, session.get('user_id')))
    if cur.fetchone():
        flash("You have already submitted this test.", "error")
        conn.close()
        return redirect(url_for('online_tests.list_tests'))
        
    cur.execute("SELECT * FROM online_tests WHERE id = ?", (test_id,))
    test = cur.fetchone()
    
    cur.execute("SELECT * FROM online_test_questions WHERE test_id = ?", (test_id,))
    questions = cur.fetchall()
    
    if request.method == "POST":
        submitted_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur.execute("""
            INSERT INTO online_test_submissions (test_id, student_reg, status, total_marks, submitted_at)
            VALUES (?, ?, 'submitted', 0, ?)
        """, (test_id, session.get('user_id'), submitted_at))
        sub_id = cur.lastrowid
        
        for q in questions:
            ans_text = request.form.get(f"answer_{q['id']}", "")
            cur.execute("""
                INSERT INTO online_test_answers (submission_id, question_id, answer_text, marks_obtained)
                VALUES (?, ?, ?, 0)
            """, (sub_id, q['id'], ans_text))
            
        conn.commit()
        conn.close()
        flash("Test submitted successfully!", "success")
        return redirect(url_for('online_tests.list_tests'))
        
    conn.close()
    return render_template("take_test.html", test=test, questions=questions)

@online_tests_bp.route("/online-tests/<int:test_id>/submissions")
@login_required
@role_required(['admin', 'teacher'])
def view_submissions(test_id):
    conn = get_db_connection()
    cur = conn.cursor()
    
    cur.execute("SELECT * FROM online_tests WHERE id = ?", (test_id,))
    test = cur.fetchone()
    
    cur.execute("""
        SELECT s.*, st.name as student_name 
        FROM online_test_submissions s
        JOIN students st ON s.student_reg = st.reg
        WHERE s.test_id = ?
        ORDER BY s.submitted_at DESC
    """, (test_id,))
    submissions = cur.fetchall()
    
    cur.execute("SELECT SUM(max_marks) as total FROM online_test_questions WHERE test_id = ?", (test_id,))
    total = cur.fetchone()['total']
    test_max_marks = total or 0
    
    conn.close()
    return render_template("test_submissions.html", test=test, submissions=submissions, max_marks=test_max_marks)

@online_tests_bp.route("/online-tests/submissions/<int:sub_id>/grade", methods=["GET", "POST"])
@login_required
@role_required(['admin', 'teacher'])
def grade_submission(sub_id):
    conn = get_db_connection()
    cur = conn.cursor()
    
    cur.execute("""
        SELECT s.*, st.name as student_name, t.title, t.id as test_id
        FROM online_test_submissions s
        JOIN students st ON s.student_reg = st.reg
        JOIN online_tests t ON s.test_id = t.id
        WHERE s.id = ?
    """, (sub_id,))
    submission = cur.fetchone()
    
    if request.method == "POST":
        total_marks = 0
        cur.execute("SELECT * FROM online_test_answers WHERE submission_id = ?", (sub_id,))
        answers = cur.fetchall()
        for ans in answers:
            marks = int(request.form.get(f"marks_{ans['id']}", 0))
            feedback = request.form.get(f"feedback_{ans['id']}", "")
            cur.execute("""
                UPDATE online_test_answers 
                SET marks_obtained = ?, teacher_feedback = ?
                WHERE id = ?
            """, (marks, feedback, ans['id']))
            total_marks += marks
            
        cur.execute("UPDATE online_test_submissions SET status = 'graded', total_marks = ? WHERE id = ?", (total_marks, sub_id))
        conn.commit()
        conn.close()
        flash("Submission graded successfully!", "success")
        return redirect(url_for('online_tests.view_submissions', test_id=submission['test_id']))
        
    cur.execute("""
        SELECT a.*, q.question_text, q.max_marks 
        FROM online_test_answers a
        JOIN online_test_questions q ON a.question_id = q.id
        WHERE a.submission_id = ?
    """, (sub_id,))
    answers = cur.fetchall()
    
    conn.close()
    return render_template("grade_submission.html", submission=submission, answers=answers)

@online_tests_bp.route("/online-tests/submissions/<int:sub_id>/view")
@login_required
def view_graded_test(sub_id):
    conn = get_db_connection()
    cur = conn.cursor()
    
    cur.execute("""
        SELECT s.*, t.title 
        FROM online_test_submissions s
        JOIN online_tests t ON s.test_id = t.id
        WHERE s.id = ? AND s.student_reg = ?
    """, (sub_id, session.get('user_id')))
    submission = cur.fetchone()
    
    if not submission:
        flash("Unauthorized or submission not found.", "error")
        conn.close()
        return redirect(url_for('online_tests.list_tests'))
        
    cur.execute("""
        SELECT a.*, q.question_text, q.max_marks 
        FROM online_test_answers a
        JOIN online_test_questions q ON a.question_id = q.id
        WHERE a.submission_id = ?
    """, (sub_id,))
    answers = cur.fetchall()
    
    cur.execute("SELECT SUM(max_marks) as total FROM online_test_questions WHERE test_id = (SELECT test_id FROM online_test_submissions WHERE id=?)", (sub_id,))
    test_max_marks = cur.fetchone()['total']
    
    conn.close()
    return render_template("view_graded_test.html", submission=submission, answers=answers, max_marks=test_max_marks)
