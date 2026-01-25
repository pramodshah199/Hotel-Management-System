from flask import Flask, render_template, request, redirect, session
from config import get_db_connection
import hashlib
from datetime import datetime
import random
import os

app = Flask(__name__)
app.secret_key = "wh_secret_key"

@app.route('/')
def home():
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    search_city = request.args.get('city')
    currency = request.args.get('currency', 'GBP')

    cursor.execute(
        "SELECT rate_to_gbp FROM currencies WHERE currency_code=%s",
        (currency,)
    )
    rate_row = cursor.fetchone()
    rate = rate_row['rate_to_gbp'] if rate_row else 1

    if search_city:
        cursor.execute(
            "SELECT * FROM hotels WHERE city LIKE %s",
            (f"%{search_city}%",)
        )
    else:
        cursor.execute("SELECT * FROM hotels")

    hotels = cursor.fetchall()

    for h in hotels:
        h['peak_price'] = round(h['peak_price'] * rate, 2)
        h['offpeak_price'] = round(h['offpeak_price'] * rate, 2)
    
    db.close()
    return render_template(
        'index.html',
        hotels=hotels,
        currency=currency
    )

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()



@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = hash_password(request.form['password'])

        db = get_db_connection()
        cursor = db.cursor()
        cursor.execute(
            "INSERT INTO users (full_name, email, password) VALUES (%s,%s,%s)",
            (name, email, password)
        )
        db.commit()
        return redirect('/login')

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = hash_password(request.form['password'])

        db = get_db_connection()
        cursor = db.cursor(dictionary=True)
        cursor.execute(
            "SELECT * FROM users WHERE email=%s AND password=%s",
            (email, password)
        )
        user = cursor.fetchone()

        if user:
            session['user'] = user['full_name']
            session['role'] = user['role']
            return redirect('/')

        return "Invalid login details"

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

@app.route('/book/<int:hotel_id>', methods=['GET', 'POST'])
def book(hotel_id):
    if 'user' not in session:
        return redirect('/login')

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM hotels WHERE hotel_id=%s", (hotel_id,))
    hotel = cursor.fetchone()

    if request.method == 'POST':
        checkin = datetime.strptime(request.form['checkin'], "%Y-%m-%d")
        checkout = datetime.strptime(request.form['checkout'], "%Y-%m-%d")
        
        cursor.execute("""
            SELECT COUNT(*) as booked_count FROM bookings 
            WHERE hotel_id = %s AND status = 'booked'
            AND NOT (checkout_date <= %s OR checkin_date >= %s)
        """, (hotel_id, checkin.date(), checkout.date()))
        
        booked_count = cursor.fetchone()['booked_count']
        
        if booked_count >= hotel['capacity']:
            db.close()
            return "Sorry, this hotel is fully booked for the selected dates."

        nights = (checkout - checkin).days
        if nights <= 0 or nights > 30:
            return "Invalid stay duration."

        month = checkin.month
        peak = month in [4, 5, 6, 7, 8, 11, 12]
        base_price = hotel['peak_price'] if peak else hotel['offpeak_price']
        
        room_type = request.form['room_type'].strip().lower()
        guests = int(request.form['guests'])
        price_per_night = base_price

        if room_type == 'double':
            price_per_night += base_price * 0.20
            if guests == 2: price_per_night += base_price * 0.10
        elif room_type == 'family':
            price_per_night += base_price * 0.50

        advance_days = (checkin.date() - datetime.today().date()).days
        discount_rate = 0
        if 80 <= advance_days <= 90: discount_rate = 0.30
        elif 60 <= advance_days <= 79: discount_rate = 0.20
        elif 45 <= advance_days <= 59: discount_rate = 0.10

        subtotal = price_per_night * nights
        total_price = round(subtotal * (1 - discount_rate), 2)
        booking_code = "WH" + str(random.randint(10000, 99999))

        cursor.execute("SELECT user_id FROM users WHERE full_name=%s", (session['user'],))
        user_id = cursor.fetchone()['user_id']

        cursor.execute("""
            INSERT INTO bookings (booking_code, user_id, hotel_id, room_type, guests, 
            checkin_date, checkout_date, booking_date, total_price, discount, status)
            VALUES (%s,%s,%s,%s,%s,%s,%s,CURDATE(),%s,%s,'booked')
        """, (booking_code, user_id, hotel_id, room_type, guests, checkin.date(), checkout.date(), total_price, discount_rate))
        
        db.commit()
        db.close()
        return redirect(f"/receipt/{booking_code}")

    db.close()
    return render_template('booking.html', hotel=hotel)

@app.route('/receipt/<booking_code>')
def receipt(booking_code):
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    cursor.execute("""
        SELECT b.*, h.city
        FROM bookings b
        JOIN hotels h ON b.hotel_id = h.hotel_id
        WHERE b.booking_code=%s
    """, (booking_code,))

    booking = cursor.fetchone()
    return render_template('receipt.html', booking=booking)

@app.route('/cancel/<booking_code>', methods=['POST'])
def cancel_booking(booking_code):
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM bookings WHERE booking_code=%s",
        (booking_code,)
    )
    booking = cursor.fetchone()

    if not booking:
        return "Booking not found"

    days_since_booking = (datetime.today().date() - booking['booking_date']).days
    charge = 0

    if days_since_booking < 30:
        charge = booking['total_price']
    elif 30 <= days_since_booking <= 60:
        charge = booking['total_price'] * 0.5

    cursor.execute("""
        UPDATE bookings
        SET status='cancelled', cancellation_charge=%s
        WHERE booking_code=%s
    """, (charge, booking_code))

    db.commit()

    return f"""
    Booking Cancelled<br>
    Cancellation Charge: GBP {round(charge,2)}<br>
    <a href="/">Home</a>
    """

@app.route('/admin')
def admin_dashboard():
    if 'role' not in session or session['role'] != 'admin':
        return "Access Denied"

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    cursor.execute("""
        SELECT MONTH(booking_date) AS month,
               SUM(total_price) AS total
        FROM bookings
        WHERE status='booked'
        GROUP BY MONTH(booking_date)
    """)
    monthly = cursor.fetchall()

    cursor.execute("""
        SELECT h.city, SUM(b.total_price) AS total
        FROM bookings b
        JOIN hotels h ON b.hotel_id = h.hotel_id
        WHERE b.status='booked'
        GROUP BY h.city
    """)
    hotel_sales = cursor.fetchall()

    cursor.execute("""
        SELECT u.full_name, SUM(b.total_price) AS total
        FROM bookings b
        JOIN users u ON b.user_id = u.user_id
        WHERE b.status='booked'
        GROUP BY u.full_name
        ORDER BY total DESC
        LIMIT 5
    """)
    customers = cursor.fetchall()

    return render_template(
        'admin.html',
        monthly=monthly,
        hotel_sales=hotel_sales,
        customers=customers
    )


@app.route('/change-password', methods=['GET', 'POST'])
def change_password():
    if 'user' not in session:
        return redirect('/login')

    if request.method == 'POST':
        old_password = hash_password(request.form['old_password'])
        new_password = hash_password(request.form['new_password'])

        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM users WHERE full_name=%s AND password=%s",
            (session['user'], old_password)
        )
        user = cursor.fetchone()

        if not user:
            return "Old password is incorrect"

        cursor.execute(
            "UPDATE users SET password=%s WHERE user_id=%s",
            (new_password, user['user_id'])
        )
        db.commit()

        return "Password changed successfully"

    return render_template('change_password.html')




@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form['email']
        new_password = request.form['new_password']

  
        hashed_password = hash_password(new_password)

        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

     
        cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()

        if not user:
            return "No account found with this email"

    
        cursor.execute(
            "UPDATE users SET password=%s WHERE user_id=%s",
            (hashed_password, user['user_id'])
        )
        db.commit()

        return "Password reset successfully. You can now log in."

    return render_template('forgot_password.html')


# @app.route("/init-db")
# def init_db():
#     sql_script = """
#     CREATE DATABASE IF NOT EXISTS hotel_booking_system;
#     USE hotel_booking_system;

#     CREATE TABLE IF NOT EXISTS currencies (
#         currency_code VARCHAR(3) PRIMARY KEY,
#         rate_to_gbp DECIMAL(10,4) NOT NULL
#     );

#     CREATE TABLE IF NOT EXISTS hotels (
#         hotel_id INT AUTO_INCREMENT PRIMARY KEY,
#         city VARCHAR(100) NOT NULL,
#         capacity INT NOT NULL,
#         peak_price DECIMAL(10,2) NOT NULL,
#         offpeak_price DECIMAL(10,2) NOT NULL
#     );

#     INSERT IGNORE INTO hotels (city, capacity, peak_price, offpeak_price) VALUES
#     ('Aberdeen', 90, 140.00, 70.00),
#     ('Belfast', 80, 130.00, 70.00),
#     ('Birmingham', 110, 150.00, 75.00),
#     ('Bristol', 100, 140.00, 70.00),
#     ('Cardiff', 90, 130.00, 70.00),
#     ('Edinburgh', 120, 160.00, 80.00),
#     ('Glasgow', 140, 150.00, 75.00),
#     ('London', 160, 200.00, 100.00),
#     ('Manchester', 150, 180.00, 90.00),
#     ('New Castle', 90, 120.00, 70.00),
#     ('Norwich', 90, 130.00, 70.00),
#     ('Nottingham', 110, 130.00, 70.00),
#     ('Oxford', 90, 180.00, 90.00),
#     ('Plymouth', 80, 180.00, 90.00),
#     ('Swansea', 70, 130.00, 70.00),
#     ('Bournemouth', 90, 130.00, 70.00),
#     ('Kent', 100, 140.00, 80.00);

#     CREATE TABLE IF NOT EXISTS users (
#         user_id INT AUTO_INCREMENT PRIMARY KEY,
#         full_name VARCHAR(100) NOT NULL,
#         email VARCHAR(100) UNIQUE NOT NULL,
#         password VARCHAR(255) NOT NULL,
#         role ENUM('customer','admin') DEFAULT 'customer'
#     );

#     CREATE TABLE IF NOT EXISTS bookings (
#         booking_id INT AUTO_INCREMENT PRIMARY KEY,
#         booking_code VARCHAR(10) UNIQUE NOT NULL,
#         user_id INT NOT NULL,
#         hotel_id INT NOT NULL,
#         room_type ENUM('single','double','family') NOT NULL,
#         guests INT NOT NULL,
#         checkin_date DATE NOT NULL,
#         checkout_date DATE NOT NULL,
#         booking_date DATE NOT NULL,
#         total_price DECIMAL(10,2) NOT NULL,
#         discount DECIMAL(5,2) DEFAULT 0.00,
#         status ENUM('booked','cancelled') DEFAULT 'booked',
#         cancellation_charge DECIMAL(10,2) DEFAULT 0.00,
#         FOREIGN KEY (user_id) REFERENCES users(user_id),
#         FOREIGN KEY (hotel_id) REFERENCES hotels(hotel_id)
#     );
#     """

#     conn = get_db_connection()
#     cursor = conn.cursor()

#     for statement in sql_script.split(";"):
#         stmt = statement.strip()
#         if stmt:
#             cursor.execute(stmt)

#     conn.commit()
#     cursor.close()
#     conn.close()

#     return {"message": "Database initialized successfully"}, 200


if __name__ == "__main__":
    # Local testing
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)
