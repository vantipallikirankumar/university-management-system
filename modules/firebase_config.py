import firebase_admin
from firebase_admin import credentials, firestore
import os

def initialize_firebase():
    """Initializes Firebase Admin SDK using the service account key."""
    # Check if the service account key exists in the root directory
    key_path = os.path.join(os.getcwd(), 'serviceAccountKey.json')
    
    if not os.path.exists(key_path):
        print("[WARNING] Firebase serviceAccountKey.json not found. Firestore features will be disabled.")
        return None
    
    try:
        # Check if already initialized to avoid error
        if not firebase_admin._apps:
            cred = credentials.Certificate(key_path)
            firebase_admin.initialize_app(cred)
            print("[OK] Firebase Admin SDK initialized successfully.")
        return firestore.client()
    except Exception as e:
        print(f"[ERROR] Failed to initialize Firebase: {e}")
        return None

# Global Firestore client
db = initialize_firebase()

def get_firestore_db():
    global db
    if db is None:
        db = initialize_firebase()
    return db
