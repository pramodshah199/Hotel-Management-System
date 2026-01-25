from flask import Flask, render_template, request, redirect, session
from config import get_db_connection
import hashlib
from datetime import datetime
import random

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


if __name__ == '__main__':
    app.run(debug=True)
