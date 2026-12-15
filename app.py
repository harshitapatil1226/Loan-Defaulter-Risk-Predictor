from flask import Flask, render_template, request
import pickle
import numpy as np

app = Flask(__name__)

# Load trained model
model = pickle.load(open("model.pkl", "rb"))

@app.route('/')
def home():
    return render_template("index.html")

@app.route('/predict', methods=['POST'])
def predict():

    age = int(request.form['age'])
    income = int(request.form['income'])
    loan = int(request.form['loan'])
    credit = int(request.form['credit'])

    data = np.array([[age, income, loan, credit]])

    prediction = model.predict(data)

    if prediction[0] == 1:
        result = "High Risk (Loan Defaulter)"
    else:
        result = "Low Risk (Safe Customer)"

    return render_template("index.html", prediction=result)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)