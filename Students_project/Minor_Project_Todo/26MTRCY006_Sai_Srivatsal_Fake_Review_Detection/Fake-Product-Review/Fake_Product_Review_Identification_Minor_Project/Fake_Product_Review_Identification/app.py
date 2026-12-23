from pathlib import Path
from datetime import datetime
import sqlite3,json,joblib
from flask import Flask,render_template,request,redirect,url_for,flash
BASE=Path(__file__).resolve().parent
app=Flask(__name__); app.secret_key="change-this-development-secret"
MODEL=BASE/"models/review_classifier.joblib"; META=BASE/"models/metadata.json"; DB=BASE/"reviews.db"
if not MODEL.exists(): raise RuntimeError("Run python train_model.py first.")
model=joblib.load(MODEL)
metadata=json.loads(META.read_text()) if META.exists() else {}
def db():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
with db() as c:
 c.execute("""CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, review TEXT, label TEXT, confidence REAL, created TEXT)""")
@app.route("/",methods=["GET","POST"])
def index():
 result=None; review=""
 if request.method=="POST":
  review=request.form.get("review","").strip()
  if len(review)<15: flash("Please enter at least 15 characters.","warning")
  elif len(review)>5000: flash("Review must be under 5,000 characters.","warning")
  else:
   label=str(model.predict([review])[0]); probs=model.predict_proba([review])[0]
   confidence=float(max(probs))*100
   result={"label":label,"confidence":round(confidence,1)}
   with db() as c: c.execute("INSERT INTO history(review,label,confidence,created) VALUES(?,?,?,?)",(review,label,confidence,datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
 return render_template("index.html",result=result,review=review,metadata=metadata)
@app.route("/history")
def history():
 with db() as c:
  rows=c.execute("SELECT * FROM history ORDER BY id DESC LIMIT 100").fetchall()
  total=c.execute("SELECT COUNT(*) FROM history").fetchone()[0]
  fake=c.execute("SELECT COUNT(*) FROM history WHERE label='fake'").fetchone()[0]
 return render_template("history.html",rows=rows,total=total,fake=fake)
@app.route("/clear",methods=["POST"])
def clear():
 with db() as c: c.execute("DELETE FROM history")
 flash("History cleared.","success"); return redirect(url_for("history"))
@app.route("/about")
def about(): return render_template("about.html",metadata=metadata)
if __name__=="__main__": app.run(debug=True)
