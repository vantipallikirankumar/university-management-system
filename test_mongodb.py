from mongodb import client

try:
    print(client.list_database_names())
except Exception as e:
    print(f"Error listing databases: {e}")

