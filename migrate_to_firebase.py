from mongodb import students, exam_results, exam_schedules
import firebase_admin
from firebase_admin import credentials, firestore
import os
import json

def migrate_mongodb_to_firestore():
    # 1. Initialize Firestore
    key_path = os.path.join(os.getcwd(), 'serviceAccountKey.json')
    if not os.path.exists(key_path):
        print("[ERROR] serviceAccountKey.json not found. Place it in the root directory first.")
        return

    if not firebase_admin._apps:
        cred = credentials.Certificate(key_path)
        firebase_admin.initialize_app(cred)
    
    db = firestore.client()
    print("[OK] Connected to Firebase Firestore.")

    # 2. Fetch Students from MongoDB
    print("Migrating Students...")
    students_list = list(students.find())
    
    batch = db.batch()
    count = 0
    for student in students_list:
        data = dict(student)
        data.pop('_id', None) # Remove MongoDB specific _id
        # Use registration number ('reg') as document ID for easier lookups
        reg = data.get('reg')
        if reg:
            doc_ref = db.collection('students').document(str(reg))
            batch.set(doc_ref, data)
            count += 1
            if count % 400 == 0: # Firestore batch limit is 500
                batch.commit()
                batch = db.batch()
    
    batch.commit()
    print(f"[OK] Migrated {count} students.")

    # 4. Migrate Exam Results
    print("Migrating Exam Results...")
    results = list(exam_results.find())
    
    batch = db.batch()
    count = 0
    for result in results:
        data = dict(result)
        data.pop('_id', None) # Remove MongoDB specific _id
        # Use numeric ID for results, or auto-generate
        doc_ref = db.collection('exam_results').document(str(data['id']))
        batch.set(doc_ref, data)
        count += 1
        if count % 400 == 0:
            batch.commit()
            batch = db.batch()
            
    batch.commit()
    print(f"[OK] Migrated {count} exam results.")

    # 5. Migrate Exam Schedules
    print("Migrating Exam Schedules...")
    schedules = list(exam_schedules.find())
    
    batch = db.batch()
    count = 0
    for sched in schedules:
        data = dict(sched)
        data.pop('_id', None) # Remove MongoDB specific _id
        doc_ref = db.collection('exam_schedules').document(str(data['id']))
        batch.set(doc_ref, data)
        count += 1
        if count % 400 == 0:
            batch.commit()
            batch = db.batch()
            
    batch.commit()
    print(f"[OK] Migrated {count} exam schedules.")

    print("\n[SUCCESS] Migration Complete!")

if __name__ == "__main__":
    migrate_mongodb_to_firestore()
