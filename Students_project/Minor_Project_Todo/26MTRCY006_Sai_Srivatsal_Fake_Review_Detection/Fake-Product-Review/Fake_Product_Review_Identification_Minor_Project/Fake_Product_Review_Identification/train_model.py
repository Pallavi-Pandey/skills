from pathlib import Path
import json, joblib, pandas as pd, matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import MultinomialNB
from sklearn.metrics import accuracy_score, classification_report, ConfusionMatrixDisplay

BASE=Path(__file__).resolve().parent
df=pd.read_csv(BASE/"data/reviews.csv").dropna()
df["review"]=df["review"].astype(str).str.strip()
df["label"]=df["label"].astype(str).str.lower().str.strip()
df=df[(df.review.str.len()>0)&df.label.isin(["fake","genuine"])]
Xtr,Xte,ytr,yte=train_test_split(df.review,df.label,test_size=.25,random_state=42,stratify=df.label)
models={
 "Logistic Regression":Pipeline([("tfidf",TfidfVectorizer(stop_words="english",ngram_range=(1,2),max_features=12000)),("clf",LogisticRegression(max_iter=1000,class_weight="balanced",random_state=42))]),
 "Multinomial Naive Bayes":Pipeline([("tfidf",TfidfVectorizer(stop_words="english",ngram_range=(1,2),max_features=12000)),("clf",MultinomialNB(alpha=.5))])
}
scores={}
for name,m in models.items():
 m.fit(Xtr,ytr); pred=m.predict(Xte); scores[name]=round(accuracy_score(yte,pred)*100,2)
 print("\n"+name+"\n"+classification_report(yte,pred,zero_division=0))
joblib.dump(models["Logistic Regression"],BASE/"models/review_classifier.joblib")
meta={"accuracies":scores,"selected_model":"Logistic Regression","rows":len(df),"note":"Synthetic teaching dataset only"}
(BASE/"models/metadata.json").write_text(json.dumps(meta,indent=2))
(BASE/"static/charts").mkdir(exist_ok=True)
plt.figure(figsize=(7,4)); plt.bar(scores.keys(),scores.values()); plt.ylabel("Accuracy (%)"); plt.title("Model comparison – demo data"); plt.ylim(0,100); plt.xticks(rotation=10); plt.tight_layout(); plt.savefig(BASE/"static/charts/model_accuracy.png",dpi=160); plt.close()
ConfusionMatrixDisplay.from_estimator(models["Logistic Regression"],Xte,yte, cmap="Blues")
plt.title("Logistic Regression confusion matrix"); plt.tight_layout(); plt.savefig(BASE/"static/charts/confusion_matrix.png",dpi=160); plt.close()
print("Saved model and charts. Scores:",scores)
