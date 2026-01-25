import mysql.connector

def get_db_connection():
    db = mysql.connector.connect(
        host="localhost",
        user="root",          
        password="1234",  
        database="hotel_booking_system"
    )
    return db