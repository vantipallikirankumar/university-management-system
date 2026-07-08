import sqlite3

# Mapping from old codes to new names
SUBJECT_MAP = {
    "m1": "Programming Fundamentals",
    "m2": "Data Structures",
    "m3": "Database Management",
    "m4": "Web Development",
    "m5": "Software Engineering"
}

def migrate():
    conn = sqlite3.connect("students.db")
    cur = conn.cursor()
    
    # Update exam_schedules
    print("Migrating exam_schedules...")
    for code, name in SUBJECT_MAP.items():
        cur.execute("UPDATE exam_schedules SET subject = ? WHERE subject = ?", (name, code))
    
    # Update exam_results
    print("Migrating exam_results...")
    for code, name in SUBJECT_MAP.items():
        cur.execute("UPDATE exam_results SET subject = ? WHERE subject = ?", (name, code))
        
    conn.commit()
    conn.close()
    print("Database migration complete.")

if __name__ == "__main__":
    migrate()
