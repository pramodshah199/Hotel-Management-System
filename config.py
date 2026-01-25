import mysql.connector

def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="pramod_sah199",
        database="hotel_booking_system"
    )
