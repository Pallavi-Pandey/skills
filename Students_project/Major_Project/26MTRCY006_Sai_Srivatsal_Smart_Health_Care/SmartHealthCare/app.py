import sqlite3
from datetime import datetime
from collections import Counter

import joblib
import numpy as np
from flask import Flask, render_template, request, redirect, url_for

app = Flask(__name__)
DB_PATH = "database.db"

# Load trained models & metadata
rf_model = joblib.load("models/rf_model.pkl")
nb_model = joblib.load("models/nb_model.pkl")
dt_model = joblib.load("models/dt_model.pkl")
metadata = joblib.load("models/metadata.pkl")

SYMPTOMS = metadata["symptoms"]
DISEASE_PROFILES = metadata["disease_profiles"]
ACCURACIES = metadata["accuracies"]

# Initialize SQLite database
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_name TEXT NOT NULL,
            symptoms TEXT NOT NULL,
            final_disease TEXT NOT NULL,
            confidence REAL NOT NULL,
            rf_pred TEXT NOT NULL,
            nb_pred TEXT NOT NULL,
            dt_pred TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

init_db()

@app.route("/", methods=["GET", "POST"])
def index():
    result = None
    selected_symptoms = []
    patient_name = ""
    error = None

    if request.method == "POST":
        patient_name = request.form.get("patient_name", "").strip() or "Anonymous"
        selected_symptoms = request.form.getlist("symptoms")

        if not selected_symptoms:
            error = "Please select at least one symptom to run a prediction."
        else:
            # Build binary feature vector
            input_vector = np.array([[1 if sym in selected_symptoms else 0 for sym in SYMPTOMS]])

            # Predict with all 3 models
            rf_pred = rf_model.predict(input_vector)[0]
            nb_pred = nb_model.predict(input_vector)[0]
            dt_pred = dt_model.predict(input_vector)[0]

            # Random Forest probability confidence
            rf_probs = rf_model.predict_proba(input_vector)[0]
            confidence = round(float(np.max(rf_probs)) * 100, 1)

            # Majority voting consensus
            votes = Counter([rf_pred, nb_pred, dt_pred])
            final_disease = votes.most_common(1)[0][0]
            info = DISEASE_PROFILES.get(final_disease, {})

            # Save record to SQLite
            formatted_syms = ", ".join(s.replace("_", " ").title() for s in selected_symptoms)
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO predictions
                (patient_name, symptoms, final_disease, confidence, rf_pred, nb_pred, dt_pred, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (patient_name, formatted_syms, final_disease, confidence, rf_pred, nb_pred, dt_pred, timestamp))
            conn.commit()
            conn.close()

            result = {
                "patient_name": patient_name,
                "final_disease": final_disease,
                "confidence": confidence,
                "description": info.get("description", ""),
                "precautions": info.get("precautions", ""),
                "specialist": info.get("specialist", "General Physician"),
                "selected_count": len(selected_symptoms),
                "model_outputs": {
                    "Random Forest": {"pred": rf_pred, "acc": ACCURACIES["Random Forest"]},
                    "Naive Bayes": {"pred": nb_pred, "acc": ACCURACIES["Naive Bayes"]},
                    "Decision Tree": {"pred": dt_pred, "acc": ACCURACIES["Decision Tree"]}
                }
            }

    symptom_list = [{"id": s, "label": s.replace("_", " ").title()} for s in SYMPTOMS]

    return render_template(
        "index.html",
        symptoms=symptom_list,
        selected_symptoms=selected_symptoms,
        patient_name=patient_name,
        result=result,
        error=error,
        accuracies=ACCURACIES
    )

@app.route("/history")
def history():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM predictions ORDER BY id DESC")
    records = cursor.fetchall()
    conn.close()
    return render_template("history.html", records=records)

@app.route("/clear-history", methods=["POST"])
def clear_history():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM predictions")
    conn.commit()
    conn.close()
    return redirect(url_for("history"))

if __name__ == "__main__":
    app.run(debug=True)
