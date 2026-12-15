
from flask import Flask, render_template, request, redirect, url_for, session
import pickle
import numpy as np
import os

from werkzeug.security import generate_password_hash, check_password_hash
from database import init_db, get_db_connection

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "change-this-secret-key-before-deployment"
)

init_db()

with open("model.pkl", "rb") as file:
    model = pickle.load(file)


# =====================================
# REASON AND SOLUTION GENERATOR
# =====================================

def generate_insights(age, income, loan, credit, prediction):

    reasons = []
    solutions = []

    loan_ratio = loan / income if income > 0 else 0

    if prediction == 1:

        # High Risk Reasons

        if credit < 650:
            reasons.append(
                "Credit score is below 650, indicating a weaker credit profile."
            )
            solutions.append(
                "Improve your credit score by paying existing EMIs and bills on time."
            )

        if income < 30000:
            reasons.append(
                "Annual income is relatively low compared with the dataset's low-risk examples."
            )
            solutions.append(
                "Consider increasing your income or adding an eligible co-applicant."
            )

        if loan_ratio > 0.8:
            reasons.append(
                "Requested loan amount is high compared with annual income."
            )
            solutions.append(
                "Consider reducing the loan amount or choosing a longer repayment period if affordable."
            )

        if not reasons:
            reasons.append(
                "The overall combination of customer details was classified as high risk by the ML model."
            )
            solutions.append(
                "Review income, existing debts, credit history and repayment capacity before applying."
            )

    else:

        # Low Risk Positive Factors

        if credit >= 650:
            reasons.append(
                "Credit score is relatively strong compared with the dataset's high-risk examples."
            )
            solutions.append(
                "Maintain your credit score by paying EMIs and bills on time."
            )

        if income >= 30000:
            reasons.append(
                "Annual income is relatively strong compared with the dataset's high-risk examples."
            )
            solutions.append(
                "Maintain stable income and manage monthly expenses responsibly."
            )

        if loan_ratio <= 0.8:
            reasons.append(
                "Loan amount is relatively manageable compared with annual income."
            )
            solutions.append(
                "Continue borrowing responsibly and avoid unnecessary additional debt."
            )

        if not reasons:
            reasons.append(
                "The overall combination of customer details was classified as low risk by the ML model."
            )
            solutions.append(
                "Continue making timely repayments and monitor your credit score."
            )

    return reasons, solutions


# =====================================
# HOME / DASHBOARD
# =====================================

@app.route('/')
def home():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    return render_template('index.html')


# =====================================
# REGISTER
# =====================================

@app.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':

        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')

        if not username or not email or not password:
            return render_template(
                'register.html',
                error="All fields are required."
            )

        if len(password) < 8:
            return render_template(
                'register.html',
                error="Password must have at least 8 characters."
            )

        if password != confirm:
            return render_template(
                'register.html',
                error="Passwords do not match."
            )

        conn = get_db_connection()

        try:
            conn.execute("""
                INSERT INTO users (username, email, password_hash)
                VALUES (?, ?, ?)
            """, (
                username,
                email,
                generate_password_hash(password)
            ))

            conn.commit()

        except Exception:
            return render_template(
                'register.html',
                error="This email is already registered."
            )

        finally:
            conn.close()

        return redirect(url_for('login', registered='1'))

    return render_template('register.html')


# =====================================
# LOGIN
# =====================================

@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':

        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        conn = get_db_connection()

        try:
            user = conn.execute(
                "SELECT * FROM users WHERE email = ?",
                (email,)
            ).fetchone()
        finally:
            conn.close()

        if user and check_password_hash(
            user['password_hash'],
            password
        ):

            session.clear()
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']

            return redirect(url_for('home'))

        return render_template(
            'login.html',
            error="Invalid email or password."
        )

    success = (
        "Registration successful! Please login."
        if request.args.get('registered') == '1'
        else None
    )

    return render_template(
        'login.html',
        success=success
    )


# =====================================
# LOGOUT
# =====================================

@app.route('/logout')
def logout():

    session.clear()

    return redirect(url_for('login'))


# =====================================
# LOAN PREDICTION
# =====================================

@app.route('/predict', methods=['POST'])
def predict():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    try:

        age = int(request.form['age'])
        income = float(request.form['income'])
        loan = float(request.form['loan'])
        credit = int(request.form['credit'])

        # Input Validation

        if not 18 <= age <= 100:
            raise ValueError(
                "Age must be between 18 and 100."
            )

        if income <= 0 or loan <= 0:
            raise ValueError(
                "Income and loan must be positive."
            )

        if not 300 <= credit <= 900:
            raise ValueError(
                "Credit score must be between 300 and 900."
            )

        # Prepare Input
        data = np.array([[
            age,
            income,
            loan,
            credit
        ]])

        # ML Prediction
        prediction = int(model.predict(data)[0])

        if prediction == 1:

            result = "High Risk (Loan Defaulter)"
            risk_type = "High Risk"

        else:

            result = "Low Risk (Safe Customer)"
            risk_type = "Low Risk"

        # Generate Reasons and Solutions
        reasons, solutions = generate_insights(
            age,
            income,
            loan,
            credit,
            prediction
        )

        # Save Prediction History
        conn = get_db_connection()

        try:

            conn.execute("""
                INSERT INTO predictions
                (user_id, age, income, loan, credit, result)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                session['user_id'],
                age,
                income,
                loan,
                credit,
                result
            ))

            conn.commit()

        finally:
            conn.close()

        return render_template(
            'index.html',
            prediction=result,
            risk_type=risk_type,
            reasons=reasons,
            solutions=solutions
        )

    except ValueError as e:

        return render_template(
            'index.html',
            error=str(e)
        )

    except Exception as e:

        print("Prediction error:", e)

        return render_template(
            'index.html',
            error="Prediction failed. Please check the model and inputs."
        )


# =====================================
# PREDICTION HISTORY
# =====================================

@app.route('/history')
def history():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()

    try:

        records = conn.execute("""
            SELECT * FROM predictions
            WHERE user_id = ?
            ORDER BY id DESC
        """, (
            session['user_id'],
        )).fetchall()

    finally:
        conn.close()

    return render_template(
        'history.html',
        records=records
    )


# =====================================
# RUN APPLICATION
# =====================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )
