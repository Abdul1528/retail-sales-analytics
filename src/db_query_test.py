from db_connection import get_connection

connection = get_connection()

cursor = connection.cursor()

cursor.execute("SHOW DATABASES;")

results = cursor.fetchall()

for row in results:
    print(row)

cursor.close()
connection.close()