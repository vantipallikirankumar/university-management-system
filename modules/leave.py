from flask import Blueprint, render_template, request, redirect, session, flash, url_for
from modules.db import get_db_connection, login_required, role_required
from datetime import datetime

leave_bp = Blueprint('leave', __name__)


@leave_bp.route("/leave")
@login_required
def leave_page():
    conn = get_db_connection()
    cur = conn.cursor()
    role = session.get('role')
    user_id = session.get('user_id')

    if role == 'student':
        cur.execute("""
            SELECT * FROM leave_applications WHERE student_reg = ?
            ORDER BY applied_at DESC
        """, (user_id,))
        applications = cur.fetchall()
        conn.close()
        return render_template("leave.html", applications=applications, role=role)

    elif role in ['admin', 'teacher']:
        branch_filter = request.args.get('branch', '')
        status_filter = request.args.get('status', '')

        query = """
            SELECT la.*, s.name as student_name, s.branch, s.semester
            FROM leave_applications la
            JOIN students s ON la.student_reg = s.reg
            WHERE 1=1
        """
        params = []
        if branch_filter:
            query += " AND s.branch = ?"
            params.append(branch_filter)
        if status_filter:
            query += " AND la.status = ?"
            params.append(status_filter)
        query += " ORDER BY la.applied_at DESC"

        cur.execute(query, params)
        applications = cur.fetchall()

        # Stats
        cur.execute("SELECT COUNT(*) FROM leave_applications WHERE status='Pending'")
        pending_count = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM leave_applications WHERE status='Approved'")
        approved_count = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM leave_applications WHERE status='Rejected'")
        rejected_count = cur.fetchone()[0]

        conn.close()

        from modules.db import BRANCHES
        return render_template("leave.html",
                               applications=applications,
                               role=role,
                               pending_count=pending_count,
                               approved_count=approved_count,
                               rejected_count=rejected_count,
                               branches=BRANCHES,
                               branch_filter=branch_filter,
                               status_filter=status_filter)


@leave_bp.route("/leave/apply", methods=["POST"])
@login_required
@role_required('student')
def apply_leave():
    try:
        leave_type = request.form.get("leave_type")
        from_date = request.form.get("from_date")
        to_date = request.form.get("to_date")
        reason = request.form.get("reason")
        student_reg = session.get('user_id')

        if not all([leave_type, from_date, to_date, reason]):
            flash("All fields are required.", "error")
            return redirect(url_for('leave.leave_page'))

        # Calculate number of days
        d1 = datetime.strptime(from_date, "%Y-%m-%d")
        d2 = datetime.strptime(to_date, "%Y-%m-%d")
        if d2 < d1:
            flash("To date must be after from date.", "error")
            return redirect(url_for('leave.leave_page'))
        days = (d2 - d1).days + 1

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO leave_applications (student_reg, leave_type, from_date, to_date, days, reason, status, applied_at)
            VALUES (?, ?, ?, ?, ?, ?, 'Pending', ?)
        """, (student_reg, leave_type, from_date, to_date, days, reason,
              datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        conn.commit()
        conn.close()

        flash("Leave application submitted successfully!", "success")
    except Exception as e:
        flash(f"Error: {str(e)}", "error")

    return redirect(url_for('leave.leave_page'))


@leave_bp.route("/leave/action/<int:leave_id>", methods=["POST"])
@login_required
@role_required(['admin', 'teacher'])
def leave_action(leave_id):
    try:
        action = request.form.get("action")  # 'Approved' or 'Rejected'
        remarks = request.form.get("remarks", "")

        if action not in ['Approved', 'Rejected']:
            flash("Invalid action.", "error")
            return redirect(url_for('leave.leave_page'))

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
            UPDATE leave_applications
            SET status = ?, remarks = ?, reviewed_by = ?, reviewed_at = ?
            WHERE id = ?
        """, (action, remarks, session.get('user_id'),
              datetime.now().strftime("%Y-%m-%d %H:%M:%S"), leave_id))
        conn.commit()
        conn.close()

        flash(f"Leave application has been {action.lower()}.", "success")
    except Exception as e:
        flash(f"Error: {str(e)}", "error")

    return redirect(url_for('leave.leave_page'))


@leave_bp.route("/leave/delete/<int:leave_id>", methods=["POST"])
@login_required
@role_required('student')
def delete_leave(leave_id):
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        # Only allow deleting own pending applications
        cur.execute("""
            DELETE FROM leave_applications
            WHERE id = ? AND student_reg = ? AND status = 'Pending'
        """, (leave_id, session.get('user_id')))
        if cur.rowcount == 0:
            flash("Cannot delete: only pending applications can be withdrawn.", "error")
        else:
            flash("Leave application withdrawn.", "success")
        conn.commit()
        conn.close()
    except Exception as e:
        flash(f"Error: {str(e)}", "error")

    return redirect(url_for('leave.leave_page'))
