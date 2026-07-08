import sqlite3
conn = sqlite3.connect("students.db")
cur = conn.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
tables = cur.fetchall()
for table in tables:
    print(f"Table: {table[0]}")
    cur.execute(f"PRAGMA table_info({table[0]})")
    for col in cur.fetchall():
        print(f"  Column: {col}")
conn.close()
