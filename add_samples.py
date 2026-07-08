from mongodb import students
from werkzeug.security import generate_password_hash

# List of sample student records
sample_students = [
    {"name": "Rajesh Kumar", "reg": "2401001", "branch": "CSE", "semester": 3, "m1": 85, "m2": 90, "m3": 78, "m4": 88, "m5": 92, "practical_marks": 45, "fee": 100000, "exam_fee": 2000},
    {"name": "Priya Sharma", "reg": "2401002", "branch": "ECE", "semester": 3, "m1": 92, "m2": 88, "m3": 95, "m4": 90, "m5": 87, "practical_marks": 48, "fee": 100000, "exam_fee": 2000},
    {"name": "Amit Singh", "reg": "2401003", "branch": "ME", "semester": 3, "m1": 75, "m2": 80, "m3": 72, "m4": 78, "m5": 85, "practical_marks": 40, "fee": 100000, "exam_fee": 2000},
    {"name": "Neha Gupta", "reg": "2401004", "branch": "CE", "semester": 3, "m1": 88, "m2": 91, "m3": 89, "m4": 92, "m5": 90, "practical_marks": 47, "fee": 100000, "exam_fee": 2000},
    {"name": "Vikram Patel", "reg": "2401005", "branch": "EE", "semester": 3, "m1": 70, "m2": 75, "m3": 68, "m4": 72, "m5": 76, "practical_marks": 38, "fee": 100000, "exam_fee": 2000},
    {"name": "Ananya Verma", "reg": "2401006", "branch": "CSE", "semester": 3, "m1": 95, "m2": 93, "m3": 97, "m4": 94, "m5": 96, "practical_marks": 49, "fee": 100000, "exam_fee": 2000},
    {"name": "Rohan Joshi", "reg": "2401007", "branch": "ECE", "semester": 3, "m1": 82, "m2": 85, "m3": 80, "m4": 83, "m5": 81, "practical_marks": 44, "fee": 100000, "exam_fee": 2000},
    {"name": "Divya Nair", "reg": "2401008", "branch": "ME", "semester": 3, "m1": 89, "m2": 87, "m3": 91, "m4": 88, "m5": 86, "practical_marks": 46, "fee": 100000, "exam_fee": 2000},
    {"name": "Arjun Desai", "reg": "2401009", "branch": "CE", "semester": 3, "m1": 78, "m2": 81, "m3": 76, "m4": 79, "m5": 82, "practical_marks": 42, "fee": 100000, "exam_fee": 2000},
    {"name": "Pooja Bhat", "reg": "2401010", "branch": "EE", "semester": 3, "m1": 91, "m2": 89, "m3": 93, "m4": 90, "m5": 92, "practical_marks": 48, "fee": 100000, "exam_fee": 2000},
]

default_hash = generate_password_hash('student123')

print("Inserting sample students into MongoDB...")
for item in sample_students:
    total = item["m1"] + item["m2"] + item["m3"] + item["m4"] + item["m5"]
    avg = total / 5
    grade = "A" if avg >= 75 else "B" if avg >= 60 else "C" if avg >= 40 else "Fail"
    
    student_doc = {
        "name": item["name"],
        "reg": item["reg"],
        "branch": item["branch"],
        "semester": item["semester"],
        "m1": item["m1"],
        "m2": item["m2"],
        "m3": item["m3"],
        "m4": item["m4"],
        "m5": item["m5"],
        "practical_marks": item["practical_marks"],
        "total": total,
        "avg": avg,
        "grade": grade,
        "fee": item["fee"],
        "exam_fee": item["exam_fee"],
        "password": default_hash
    }
    
    # Use insert_one to insert the student record into MongoDB
    if students.count_documents({"reg": item["reg"]}) == 0:
        students.insert_one(student_doc)
        print(f"Inserted: {item['name']} ({item['reg']})")
    else:
        print(f"Already exists: {item['name']} ({item['reg']})")

print("Data insertion complete!")
