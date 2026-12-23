import os
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")  # Non-interactive backend for saving plots
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.naive_bayes import MultinomialNB
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

# Create output directories
os.makedirs("models", exist_ok=True)
os.makedirs("static/charts", exist_ok=True)

# 1. Define Symptoms
SYMPTOMS = [
    "fever", "cough", "fatigue", "headache", "sore_throat",
    "shortness_of_breath", "chest_pain", "nausea", "vomiting",
    "diarrhea", "abdominal_pain", "rash", "joint_pain", "itching",
    "runny_nose", "sneezing", "dizziness", "blurred_vision",
    "excessive_thirst", "loss_of_taste_or_smell", "body_ache", "chills"
]

# 2. Define Disease Profiles
DISEASE_PROFILES = {
    "Common Cold": {
        "symptoms": ["runny_nose", "sneezing", "sore_throat", "cough", "fatigue"],
        "description": "A mild viral infection of the upper respiratory tract (nose and throat).",
        "precautions": "Rest, drink warm fluids, use saline gargles, and monitor symptoms.",
        "specialist": "General Physician"
    },
    "Influenza (Flu)": {
        "symptoms": ["fever", "cough", "fatigue", "headache", "joint_pain", "body_ache", "chills", "sore_throat"],
        "description": "A contagious respiratory illness caused by influenza viruses.",
        "precautions": "Get bed rest, stay hydrated, avoid contact with others, and consult a doctor if fever persists.",
        "specialist": "General Physician"
    },
    "Viral Respiratory (COVID-like)": {
        "symptoms": ["fever", "cough", "fatigue", "loss_of_taste_or_smell", "shortness_of_breath", "sore_throat", "body_ache"],
        "description": "A viral respiratory infection that can affect breathing, taste, and smell.",
        "precautions": "Isolate yourself, wear a mask, monitor oxygen levels, and get tested promptly.",
        "specialist": "Pulmonologist / General Physician"
    },
    "Gastroenteritis": {
        "symptoms": ["nausea", "vomiting", "diarrhea", "abdominal_pain", "fever", "fatigue"],
        "description": "Inflammation of the stomach and intestines, typically from viral or bacterial infection.",
        "precautions": "Drink oral rehydration solutions (ORS), eat bland foods, and avoid dairy or caffeine.",
        "specialist": "Gastroenterologist"
    },
    "Allergic Dermatitis": {
        "symptoms": ["rash", "itching", "fatigue"],
        "description": "Skin inflammation caused by an allergic reaction to an irritant or allergen.",
        "precautions": "Avoid known triggers, keep skin moisturized, avoid scratching, and consult a dermatologist.",
        "specialist": "Dermatologist"
    },
    "Migraine": {
        "symptoms": ["headache", "nausea", "dizziness", "blurred_vision", "fatigue"],
        "description": "A neurological condition causing intense, throbbing headaches.",
        "precautions": "Rest in a dark, quiet room, stay hydrated, reduce screen glare, and track triggers.",
        "specialist": "Neurologist"
    },
    "Diabetes Risk": {
        "symptoms": ["excessive_thirst", "fatigue", "blurred_vision", "dizziness"],
        "description": "A metabolic condition characterized by elevated blood sugar levels.",
        "precautions": "Schedule a fasting blood glucose/HbA1c test, reduce refined sugar intake, and stay active.",
        "specialist": "Endocrinologist"
    },
    "Asthma / Respiratory Issue": {
        "symptoms": ["shortness_of_breath", "cough", "chest_pain", "fatigue"],
        "description": "A condition causing narrowed and inflamed airways, leading to breathing difficulty.",
        "precautions": "Avoid smoke and dust, practice calm breathing, and seek urgent care for severe breathlessness.",
        "specialist": "Pulmonologist"
    },
    "Dengue-like Fever": {
        "symptoms": ["fever", "joint_pain", "body_ache", "headache", "rash", "chills", "fatigue", "nausea"],
        "description": "A mosquito-borne viral illness causing high fever and severe muscle/joint pain.",
        "precautions": "Stay well hydrated, avoid aspirin/ibuprofen until evaluated, and get a blood test (CBC/platelets).",
        "specialist": "General Physician / Infectious Disease"
    }
}

# 3. Generate Synthetic Training Dataset (200 samples per disease)
def generate_dataset(samples_per_disease=200, seed=42):
    rng = np.random.default_rng(seed)
    rows = []
    for disease, info in DISEASE_PROFILES.items():
        core_syms = set(info["symptoms"])
        for _ in range(samples_per_disease):
            row = {}
            for sym in SYMPTOMS:
                if sym in core_syms:
                    row[sym] = 1 if rng.random() < 0.80 else 0
                else:
                    row[sym] = 1 if rng.random() < 0.04 else 0
            # Ensure at least one core symptom is present
            if sum(row[s] for s in core_syms) == 0:
                row[next(iter(core_syms))] = 1
            row["disease"] = disease
            rows.append(row)
    return pd.DataFrame(rows)

print("Generating dataset...")
df = generate_dataset(samples_per_disease=200)
df.to_csv("models/dataset.csv", index=False)

X = df[SYMPTOMS]
y = df["disease"]

# 4. Split Data
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.20, random_state=42, stratify=y
)

# 5. Train & Evaluate Models
models = {
    "Random Forest": RandomForestClassifier(n_estimators=150, random_state=42),
    "Naive Bayes": MultinomialNB(),
    "Decision Tree": DecisionTreeClassifier(random_state=42)
}

accuracies = {}
print("\n--- Model Evaluation Results ---")
for name, model in models.items():
    model.fit(X_train, y_train)
    preds = model.predict(X_test)
    acc = accuracy_score(y_test, preds)
    accuracies[name] = round(acc * 100, 2)
    print(f"\n[{name}] Accuracy: {accuracies[name]}%")
    print(classification_report(y_test, preds))

# 6. Save Models & Metadata
joblib.dump(models["Random Forest"], "models/rf_model.pkl")
joblib.dump(models["Naive Bayes"], "models/nb_model.pkl")
joblib.dump(models["Decision Tree"], "models/dt_model.pkl")

metadata = {
    "symptoms": SYMPTOMS,
    "disease_profiles": DISEASE_PROFILES,
    "accuracies": accuracies
}
joblib.dump(metadata, "models/metadata.pkl")

# 7. Generate Accuracy Comparison Chart
plt.figure(figsize=(8, 5))
names = list(accuracies.keys())
scores = list(accuracies.values())
bars = plt.bar(names, scores, color=["#0d6efd", "#198754", "#6f42c1"], width=0.55)
plt.ylim(0, 110)
plt.ylabel("Accuracy (%)")
plt.title("Machine Learning Algorithm Accuracy Comparison")
for bar, score in zip(bars, scores):
    plt.text(bar.get_x() + bar.get_width() / 2, score + 1.5, f"{score}%", ha="center", fontweight="bold")
plt.tight_layout()
plt.savefig("static/charts/accuracy_comparison.png", dpi=150)
plt.close()

# 8. Generate Confusion Matrix for Random Forest
rf_preds = models["Random Forest"].predict(X_test)
labels = sorted(list(DISEASE_PROFILES.keys()))
cm = confusion_matrix(y_test, rf_preds, labels=labels)

plt.figure(figsize=(10, 8))
sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", xticklabels=labels, yticklabels=labels)
plt.title("Random Forest Confusion Matrix")
plt.xlabel("Predicted Disease")
plt.ylabel("Actual Disease")
plt.xticks(rotation=35, ha="right")
plt.yticks(rotation=0)
plt.tight_layout()
plt.savefig("static/charts/confusion_matrix.png", dpi=150)
plt.close()

print("\nTraining complete! Models saved to /models and charts saved to /static/charts.")
