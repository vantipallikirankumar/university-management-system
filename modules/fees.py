# pyrefly: ignore [missing-import]
from flask import Blueprint, render_template, request, session, redirect, flash, url_for
from modules.db import get_db_connection, login_required, role_required, get_student_reg_from_parent_username
import uuid
from datetime import datetime

fees_bp = Blueprint('fees', __name__)

@fees_bp.route("/fees")
@login_required
def fees():
    conn = get_db_connection()
    cur = conn.cursor()
    
    payments = []
    student_info = None
    total_fee = 0
    paid = 0
    balance = 0
    
    if session['role'] == 'student':
        # Get student core fee details
        cur.execute("SELECT fee, exam_fee FROM students WHERE reg=?", (session['user_id'],))
        student_info = cur.fetchone()
        
        total_college_fee = student_info['fee'] if student_info else 0
        total_exam_fee = student_info['exam_fee'] if student_info else 0
            
        # Get payment history
        cur.execute("SELECT * FROM fee_payments WHERE student_reg=? ORDER BY payment_date DESC", (session['user_id'],))
        payments = cur.fetchall()
        
        # Calculate paid and balance per type
        paid_college = sum([p['amount'] for p in payments if p['fee_type'] == 'College Fee'])
        paid_exam = sum([p['amount'] for p in payments if p['fee_type'] == 'Semester Exam Fee'])
        
        balance_college = total_college_fee - paid_college
        balance_exam = total_exam_fee - paid_exam
        
        return render_template("fees.html", 
                               payments=payments, 
                               total_fee=total_college_fee, 
                               paid=paid_college, 
                               balance=balance_college,
                               exam_fee=total_exam_fee,
                               paid_exam=paid_exam,
                               balance_exam=balance_exam)
        
    elif session['role'] == 'admin':
        # Admin view: See all payments
        cur.execute("""
            SELECT f.*, s.name, s.branch, s.semester 
            FROM fee_payments f
            JOIN students s ON f.student_reg = s.reg
            ORDER BY f.payment_date DESC
        """)
        payments = cur.fetchall()
        
        # Fetch student fee summaries with aggregate payments per fee type
        cur.execute("""
            SELECT 
                s.reg, 
                s.name, 
                s.branch, 
                s.semester, 
                s.fee AS total_college_fee, 
                s.exam_fee AS total_exam_fee,
                COALESCE((SELECT SUM(amount) FROM fee_payments WHERE student_reg = s.reg AND fee_type = 'College Fee'), 0) AS paid_college_fee,
                COALESCE((SELECT SUM(amount) FROM fee_payments WHERE student_reg = s.reg AND fee_type = 'Semester Exam Fee'), 0) AS paid_exam_fee
            FROM students s
            ORDER BY s.reg
        """)
        student_summaries = cur.fetchall()
        
        # Calculate totals for admin view too (optional but helpful)
        total_fee = sum([p['amount'] for p in payments])
        paid = total_fee
        balance = 0
        
        conn.close()
        return render_template("fees.html", 
                               payments=payments, 
                               student_summaries=student_summaries,
                               total_fee=total_fee, 
                               paid=paid, 
                               balance=balance)
        
    conn.close()
    
    return render_template("fees.html", 
                           payments=payments, 
                           total_fee=total_fee, 
                           paid=paid, 
                           balance=balance)

@fees_bp.route("/record_payment", methods=["POST"])
@login_required
@role_required('admin')
def record_payment():
    reg = request.form.get("reg")
    amount_str = request.form.get("amount")
    fee_type = request.form.get("fee_type", "College Fee")
    payment_mode = request.form.get("payment_mode", "Cash")
    ref_id = request.form.get("ref_id", "")
    
    try:
        amount = float(amount_str)
        if amount <= 0:
            flash("Amount must be greater than zero.", "error")
            return redirect(url_for('fees.fees'))
            
        conn = get_db_connection()
        cur = conn.cursor()
        
        # Verify student exists
        cur.execute("SELECT name FROM students WHERE reg=?", (reg,))
        student = cur.fetchone()
        if not student:
            flash(f"Student with registration ID {reg} not found.", "error")
            conn.close()
            return redirect(url_for('fees.fees'))
            
        transaction_id = ref_id.strip() if ref_id.strip() else "TXN" + str(uuid.uuid4()).split('-')[0].upper()
        payment_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        status_str = f"Completed ({payment_mode})" if payment_mode else "Completed"
        
        cur.execute("""
            INSERT INTO fee_payments (student_reg, amount, fee_type, payment_date, transaction_id, status)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (reg, amount, fee_type, payment_date, transaction_id, status_str))
        conn.commit()
        conn.close()
        
        flash(f"Recorded payment of ₹{amount} for {fee_type} (Student: {student['name']}) successfully.", "success")
        
    except ValueError:
        flash("Invalid payment amount.", "error")
    except Exception as e:
        flash(f"Error recording payment: {e}", "error")
        
    return redirect(url_for('fees.fees'))

@fees_bp.route("/pay_fee", methods=["POST"])
@login_required
@role_required(['student', 'parent'])
def pay_fee():
    amount_str = request.form.get("amount")
    fee_type = request.form.get("fee_type", "College Fee")
    reg = request.form.get("reg") or session.get('user_id')
    
    if session['role'] == 'parent':
        username = session.get('user_id', '')
        if username.startswith('parent'):
            reg = get_student_reg_from_parent_username(username)
            
    try:
        amount = float(amount_str)
        if amount <= 0:
            flash("Amount must be greater than zero.", "error")
            if session['role'] == 'parent':
                return redirect(url_for('dashboard.parent'))
            return redirect(url_for('fees.fees'))
            
        transaction_id = "TXN" + str(uuid.uuid4()).split('-')[0].upper()
        payment_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO fee_payments (student_reg, amount, fee_type, payment_date, transaction_id, status)
            VALUES (?, ?, ?, ?, ?, 'Completed (Online)')
        """, (reg, amount, fee_type, payment_date, transaction_id))
        conn.commit()
        conn.close()
        
        flash(f"Payment of ₹{amount} for {fee_type} was successful! Transaction ID: {transaction_id}", "success")
        
    except ValueError:
        flash("Invalid payment amount.", "error")
        
    if session['role'] == 'parent':
        return redirect(url_for('dashboard.parent'))
    return redirect(url_for('fees.fees'))

@fees_bp.route("/update_student_fee", methods=["POST"])
@login_required
@role_required('admin')
def update_student_fee():
    reg = request.form.get("reg")
    new_fee = request.form.get("fee")
    new_exam_fee = request.form.get("exam_fee")
    
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        if new_fee:
            cur.execute("UPDATE students SET fee=? WHERE reg=?", (float(new_fee), reg))
        if new_exam_fee:
            cur.execute("UPDATE students SET exam_fee=? WHERE reg=?", (float(new_exam_fee), reg))
        conn.commit()
        conn.close()
        flash(f"Updated fees for {reg} successfully.", "success")
    except Exception as e:
        flash(f"Error updating fee: {e}", "error")
        
    return redirect(url_for('fees.fees'))

@fees_bp.route("/receipt/<transaction_id>")
@login_required
def view_receipt(transaction_id):
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Get payment info with student details
    cur.execute("""
        SELECT f.*, s.name, s.branch, s.semester, s.reg
        FROM fee_payments f
        JOIN students s ON f.student_reg = s.reg
        WHERE f.transaction_id=?
    """, (transaction_id,))
    payment = cur.fetchone()
    conn.close()
    
    if not payment:
        flash("Transaction not found.", "error")
        if session['role'] == 'parent':
            return redirect(url_for('dashboard.parent'))
        return redirect(url_for('fees.fees'))
        
    # Check permission (must be admin or the student themselves or parent)
    if session['role'] == 'student' and session['user_id'] != payment['reg']:
        flash("Unauthorized access.", "error")
        return redirect(url_for('fees.fees'))
    elif session['role'] == 'parent' and get_student_reg_from_parent_username(session['user_id']) != payment['reg']:
        flash("Unauthorized access.", "error")
        return redirect(url_for('dashboard.parent'))
        
    return render_template("receipt.html", payment=payment)
