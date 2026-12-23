# Fake Product Review Identification – Minor Project

A Flask web application demonstrating NLP-based fake/genuine product review classification.

## Algorithms
- TF-IDF text feature extraction (unigrams and bigrams)
- Logistic Regression (default classifier)
- Multinomial Naive Bayes (comparison baseline)

## Setup
Python 3.10+ recommended.

**Windows**
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python train_model.py
python app.py
```

**macOS/Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python train_model.py
python app.py
```
Open http://127.0.0.1:5000

## Dataset and limitations
`data/reviews.csv` contains small, synthetic classroom examples. It is included to make the project runnable and demonstrate the full workflow, not to establish actual fake-review detection accuracy. The classifier may learn simplistic wording patterns and will not reliably detect sophisticated deception. Replace it with a large, representative, independently labelled and legally usable dataset before any serious evaluation. Do not use predictions as proof of fraud; use human review.

## Security
This is a local development demo. Before deployment, replace the development secret key, turn off debug mode, add authentication and CSRF protection, apply rate limits, and establish a privacy/retention policy. Avoid entering personal or payment information.
