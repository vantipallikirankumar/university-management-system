from flask import Blueprint, render_template, request, session, jsonify, url_for
from modules.db import get_db_connection, login_required, SUBJECTS, BRANCHES, get_student_reg_from_parent_username
from datetime import datetime

ai_assistant_bp = Blueprint('ai_assistant', __name__)

def analyze_student_profile(reg):
    conn = get_db_connection()
    cur = conn.cursor()
    
    # 1. Fetch student info
    cur.execute("SELECT * FROM students WHERE reg=?", (reg,))
    student = cur.fetchone()
    if not student:
        conn.close()
        return None
        
    # 2. Fetch attendance summary
    cur.execute("SELECT status FROM attendance WHERE reg=?", (reg,))
    attendance = cur.fetchall()
    present_count = sum(1 for a in attendance if a['status'].lower() == 'present')
    total_classes = len(attendance)
    attendance_rate = round((present_count / total_classes * 100), 1) if total_classes > 0 else 0.0
    
    # 3. Fetch exam grades
    cur.execute("SELECT subject, marks_obtained, total_marks FROM exam_results WHERE student_reg=?", (reg,))
    results = cur.fetchall()
    
    # 4. Fetch assignments status
    cur.execute("SELECT COUNT(*) FROM assignments")
    total_assignments = cur.fetchone()[0] or 0
    cur.execute("SELECT COUNT(*) FROM assignment_submissions WHERE student_reg=?", (reg,))
    submitted_assignments = cur.fetchone()[0] or 0
    pending_assignments = max(0, total_assignments - submitted_assignments)
    
    # 5. Fetch upcoming exams
    cur.execute("SELECT * FROM exam_schedules WHERE branch=? AND semester=? ORDER BY exam_date LIMIT 3", 
                (student['branch'], student['semester']))
    upcoming_exams = cur.fetchall()
    
    conn.close()
    
    # Heuristics analysis
    average_score = student['avg'] or 0.0
    
    # Predict risk status
    risk_level = "Low"
    risk_color = "success"
    risk_factors = []
    
    if attendance_rate > 0 and attendance_rate < 75:
        risk_level = "Medium"
        risk_color = "warning"
        risk_factors.append(f"Attendance rate of {attendance_rate}% is below the university 75% mandate.")
        
    if average_score > 0 and average_score < 50:
        risk_level = "High" if risk_level == "Medium" else "Medium"
        risk_color = "danger" if risk_level == "High" else "warning"
        risk_factors.append(f"Academic subject score average of {average_score}% is under performing.")
        
    if pending_assignments > 2:
        risk_factors.append(f"Has {pending_assignments} pending assignments.")
        
    recommendations = []
    if attendance_rate < 75:
        recommendations.append("Prioritize attending all classes this week to bring up your attendance rate.")
    if average_score < 60:
        recommendations.append("Join peer peer-learning groups or schedule a sync session with your course instructor.")
    if pending_assignments > 0:
        recommendations.append(f"Complete the outstanding {pending_assignments} assignments before their respective deadlines.")
        
    # Analyze weakest subject
    subject_scores = {
        'Programming Fundamentals': student['m1'] or 0,
        'Data Structures': student['m2'] or 0,
        'Database Management': student['m3'] or 0,
        'Web Development': student['m4'] or 0,
        'Software Engineering': student['m5'] or 0
    }
    weakest_subject = min(subject_scores, key=subject_scores.get)
    weakest_score = subject_scores[weakest_subject]
    
    if weakest_score < 70:
        recommendations.append(f"Focus extra study hours on '{weakest_subject}' (current score: {weakest_score}%) by reviewing the core syllabus and notes.")
        
    if not recommendations:
        recommendations.append("Excellent work! Continue maintaining your current routine and explore advanced elective readings.")
        
    return {
        'name': student['name'],
        'reg': student['reg'],
        'branch': student['branch'],
        'semester': student['semester'],
        'attendance_rate': attendance_rate,
        'average_score': average_score,
        'pending_assignments': pending_assignments,
        'risk_level': risk_level,
        'risk_color': risk_color,
        'risk_factors': risk_factors,
        'recommendations': recommendations,
        'weakest_subject': weakest_subject,
        'weakest_score': weakest_score,
        'upcoming_exams': [dict(e) for e in upcoming_exams]
    }

@ai_assistant_bp.route("/ai_advisor")
@login_required
def ai_advisor_page():
    # If parent is viewing, retrieve their linked student
    role = session.get('role')
    user_id = session.get('user_id')
    student_reg = user_id
    
    if role == 'parent':
        student_reg = get_student_reg_from_parent_username(user_id)
    elif role in ['admin', 'teacher']:
        # Teachers and admins can select a student to analyze, default to first student
        student_reg = request.args.get('reg')
        if not student_reg:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SELECT reg FROM students LIMIT 1")
            row = cur.fetchone()
            conn.close()
            student_reg = row['reg'] if row else None
            
    profile = analyze_student_profile(student_reg) if student_reg else None
    
    # Get lists of students for teachers/admins
    all_students = []
    if role in ['admin', 'teacher']:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT reg, name FROM students ORDER BY name")
        all_students = [dict(r) for r in cur.fetchall()]
        conn.close()
        
    return render_template("ai_advisor.html", profile=profile, all_students=all_students, selected_reg=student_reg)

@ai_assistant_bp.route("/ai_advisor/query", methods=["POST"])
@login_required
def ai_advisor_query():
    query = request.form.get("query", "").strip().lower()
    reg = request.form.get("reg", "").strip()
    
    if not reg:
        role = session.get('role')
        user_id = session.get('user_id')
        reg = user_id
        if role == 'parent':
            reg = get_student_reg_from_parent_username(user_id)
            
    profile = analyze_student_profile(reg)
    if not profile:
        return jsonify({"response": "I could not locate the student academic profile. Please verify credentials."})
        
    response_text = ""
    
    # Heuristic Chatbot Responses
    if any(k in query for k in ["hello", "hi", "hey", "greetings"]):
        response_text = f"Hello! I am your AI Academic Advisor. I have loaded the academic profile for **{profile['name']}** (ID: {profile['reg']}). How can I assist you today? You can ask about: 'academic risk', 'how to improve my grades', 'attendance status', or 'upcoming exams'."
        
    elif any(k in query for k in ["risk", "fail", "standing", "status", "performance"]):
        if profile['risk_level'] == "Low":
            response_text = f"Based on my predictive models, **{profile['name']}** has a **Low Risk** academic standing. Attendance is at {profile['attendance_rate']}% and average marks are {profile['average_score']}%. Keep up the excellent work!"
        else:
            response_text = f"Attention: **{profile['name']}** has a **{profile['risk_level']} Risk** academic status. Primary factors:<ul>"
            for factor in profile['risk_factors']:
                response_text += f"<li>{factor}</li>"
            response_text += "</ul>Here are the suggested actions:<ul>"
            for rec in profile['recommendations']:
                response_text += f"<li>{rec}</li>"
            response_text += "</ul>"
            
    elif any(k in query for k in ["attendance", "absent", "class"]):
        response_text = f"**{profile['name']}** has an attendance rate of **{profile['attendance_rate']}%**."
        if profile['attendance_rate'] < 75:
            response_text += f" This is below the required 75% minimum threshold. The student is at risk of being debarred from the semester examinations. I recommend attending all remaining lectures immediately."
        else:
            response_text += " This meets the university requirements. Keep attending classes regularly to stay on track."
            
    elif any(k in query for k in ["grade", "mark", "score", "cgpa", "improve", "study", "recommend"]):
        cgpa = round((profile['average_score'] / 10.0), 2)
        response_text = f"**{profile['name']}** has an average score of **{profile['average_score']}%** (equivalent to **{cgpa} CGPA**).<br><br>"
        response_text += f"My diagnosis shows that the weakest subject area is **'{profile['weakest_subject']}'** with a score of **{profile['weakest_score']}%**."
        response_text += "<br><strong>Improvement Action Plan:</strong><ul>"
        for rec in profile['recommendations']:
            response_text += f"<li>{rec}</li>"
        response_text += "</ul>I highly recommend checking the **Courses & Notes** section to review study sheets uploaded for this subject."
        
    elif any(k in query for k in ["exam", "schedule", "date", "upcoming"]):
        if profile['upcoming_exams']:
            response_text = f"Here are the upcoming examinations scheduled for **{profile['name']}**:<br><ul>"
            for exam in profile['upcoming_exams']:
                response_text += f"<li><strong>{exam['subject']}</strong>: Scheduled on {exam['exam_date']} at {exam['start_time']} (Room: {exam['room']})</li>"
            response_text += "</ul>Make sure to prepare structured revision notes using active recall techniques!"
        else:
            response_text = f"There are no upcoming exam schedules logged in my system for **{profile['name']}**'s branch and semester."
            
    else:
        response_text = f"I am here to guide **{profile['name']}**'s academic journey. I noticed their average score is **{profile['average_score']}%** and attendance is **{profile['attendance_rate']}%**. If you're looking for specific recommendations, try asking: 'how can I improve grades?', 'am I at risk?', or 'view upcoming exams'."

    return jsonify({
        "response": response_text,
        "risk_level": profile['risk_level'],
        "risk_color": profile['risk_color']
    })
