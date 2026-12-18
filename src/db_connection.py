import mysql.connector
from mysql.connector import Error
from getpass import getpass


def get_connection():
    connection = mysql.connector.connect(
        host="localhost",
        port=3306,
        user="retail_ai",
        password=getpass("Enter MySQL password: "),
        database="retail_sales_analytics"
    )

    return connection


if __name__ == "__main__":
    try:
        connection = get_connection()

        if connection.is_connected():
            print("MySQL connection successful!")
            print("Database:", connection.database)

        connection.close()
        print("Connection closed successfully.")

    except Error as e:
        print("Database connection failed:", e)