from flask import Blueprint, render_template, request, session, redirect, flash, url_for
from modules.db import get_db_connection, login_required, role_required
from datetime import datetime

messages_bp = Blueprint('messages', __name__)

@messages_bp.route("/messages")
@login_required
def messages():
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Inbox: messages sent to me
    cur.execute("""
        SELECT * FROM messages 
        WHERE receiver_id=? 
        ORDER BY sent_at DESC
    """, (session['user_id'],))
    inbox = cur.fetchall()
    
    # Sent: messages sent by me
    cur.execute("""
        SELECT * FROM messages 
        WHERE sender_id=? 
        ORDER BY sent_at DESC
    """, (session['user_id'],))
    sent = cur.fetchall()
    
    conn.close()
    
    return render_template("messages.html", inbox=inbox, sent=sent)

@messages_bp.route("/send_message", methods=["POST"])
@login_required
def send_message():
    receiver_id = request.form.get("receiver_id")
    subject = request.form.get("subject")
    content = request.form.get("content")
    sent_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Very basic validation if receiver exists. In real app, check students/parents/admins table
    
    cur.execute("""
        INSERT INTO messages (sender_id, receiver_id, subject, content, sent_at, is_read)
        VALUES (?, ?, ?, ?, ?, 0)
    """, (session['user_id'], receiver_id, subject, content, sent_at))
    conn.commit()
    conn.close()
    
    flash("Message sent successfully!", "success")
    return redirect(url_for('messages.messages'))
