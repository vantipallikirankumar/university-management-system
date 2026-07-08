import sqlite3, datetime

conn = sqlite3.connect('students.db')
cur = conn.cursor()

branches = ['CSE', 'ECE', 'ME', 'CE', 'EE']
subjects = ['m1', 'm2', 'm3', 'm4', 'm5']
base_date = datetime.date(2026, 5, 1)

for i, branch in enumerate(branches):
    for j, subj in enumerate(subjects):
        exam_date = (base_date + datetime.timedelta(days=i*7 + j)).isoformat()
        start_time = f"09:{10 + j*10:02d}"
        end_time = f"10:{10 + j*10:02d}"
        room = f"Room {i+1}{j+1}"
        cur.execute('INSERT INTO exam_schedules (branch, semester, subject, exam_date, start_time, end_time, room) VALUES (?,?,?,?,?,?,?)',
                    (branch, 4, subj, exam_date, start_time, end_time, room))

conn.commit()
print('Inserted exam schedules for all branches, semester 4')
conn.close()
