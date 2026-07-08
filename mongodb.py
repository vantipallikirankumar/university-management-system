import os
from pymongo import MongoClient

# Read MongoDB URI from environment variables or prompt the user.
MONGO_URI = os.environ.get("MONGO_URI")

if not MONGO_URI:
    username = os.environ.get("MONGO_USER", "youtubepy")
    password = os.environ.get("MONGO_PASSWORD")
    
    if not password:
        print("\n=== MongoDB Atlas Credentials Setup ===")
        custom_user = input(f"Enter MongoDB username [default: {username}]: ").strip()
        if custom_user:
            username = custom_user
        password = input("Enter MongoDB password: ").strip()
        print("=======================================\n")
        
    # URL-encode credentials to safely handle special characters
    from urllib.parse import quote_plus
    encoded_user = quote_plus(username)
    encoded_password = quote_plus(password)
    MONGO_URI = f"mongodb+srv://{encoded_user}:{encoded_password}@cluster0.gri6vkl.mongodb.net/?appName=Cluster0"

client = MongoClient(MONGO_URI)

# Select the database (using 'students_db' as default database name)
db = client.get_database("students_db")

# Collections
students = db["students"]
exam_results = db["exam_results"]
exam_schedules = db["exam_schedules"]
