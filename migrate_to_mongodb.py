import sqlite3
from mongodb import client, db

def migrate_to_mongodb():
    print("Starting migration from SQLite to MongoDB...")
    
    # 1. Connect to SQLite database
    sqlite_conn = sqlite3.connect("students.db")
    sqlite_conn.row_factory = sqlite3.Row
    sqlite_cur = sqlite_conn.cursor()

    # 2. Retrieve all table names from SQLite master list
    sqlite_cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = [row['name'] for row in sqlite_cur.fetchall()]

    print(f"Found {len(tables)} tables to migrate.")

    # 3. Loop through tables and migrate to MongoDB collections
    for table_name in tables:
        # Skip SQLite internal system tables
        if table_name == 'sqlite_sequence':
            continue
            
        print(f"Migrating table '{table_name}'...")
        
        # Fetch all rows from current SQLite table
        sqlite_cur.execute(f"SELECT * FROM {table_name}")
        rows = sqlite_cur.fetchall()
        
        if not rows:
            print(f"  Table '{table_name}' is empty. Skipping.")
            continue
            
        # MongoDB collection mapping
        collection = db[table_name]
        
        # Clear existing data in the collection to ensure clean run
        collection.delete_many({})
        
        # Convert sqlite Rows to native dictionaries
        documents = [dict(row) for row in rows]
        
        # Bulk insert documents into MongoDB collection
        result = collection.insert_many(documents)
        print(f"  [OK] Migrated {len(result.inserted_ids)} records to '{table_name}' collection.")

    sqlite_conn.close()
    print("\n[SUCCESS] SQLite to MongoDB Migration Complete!")

if __name__ == "__main__":
    migrate_to_mongodb()
