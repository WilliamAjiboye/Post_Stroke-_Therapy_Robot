from flask import Flask, render_template, jsonify
from web.state import latest_data

app = Flask(__name__)

@app.route("/")
def dashboard():
    return render_template("dashboard.html")

@app.route("/data")
def data():
    return jsonify(latest_data)