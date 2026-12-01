from app.database.db import initialize_database, check_database

initialize_database()

print("MY DESK database initialized!")
print("Tables created:")

for table in check_database():
    print(f" - {table}")