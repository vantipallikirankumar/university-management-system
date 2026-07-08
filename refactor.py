import os

with open("c:\\student_result_website\\app.py", "r", encoding='utf-8') as f:
    lines = f.readlines()

new_lines = lines[:374]

imports = """
from modules.auth import auth_bp
from modules.dashboard import dashboard_bp
from modules.attendance import attendance_bp
from modules.assignments import assignments_bp
from modules.exam import exam_bp

app.register_blueprint(auth_bp)
app.register_blueprint(dashboard_bp)
app.register_blueprint(attendance_bp)
app.register_blueprint(assignments_bp)
app.register_blueprint(exam_bp)

# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
"""

new_lines.append(imports)

with open("c:\\student_result_website\\app.py", "w", encoding='utf-8') as f:
    f.writelines(new_lines)
