# ReviewPulse — Sentiment Analysis of Product Reviews

A full-stack Flask web application for classifying customer product reviews into **Positive**, **Negative**, and **Neutral** sentiments using a custom **NLP + TF-IDF + Logistic Regression** pipeline and **SQLite** persistence.

## Key Features

- **Custom NLP & Machine Learning Engine**:
  - Modular NLP preprocessing ([`app/services/nlp_preprocessor.py`](app/services/nlp_preprocessor.py)): HTML entity decoding, URL stripping, contraction expansion, negation & qualifier preservation (`not`, `never`, `too`, `very`, `out`, `off`, `down`, `again`), and WordNet lemmatization with offline fallback.
  - `TfidfVectorizer` (unigrams & bigrams) + balanced `LogisticRegression`, returning class probabilities and top contributing n-grams.
  - Reproducible offline training and 5-candidate tuning pipeline ([`ml/train.py`](ml/train.py)) trained on genuine Amazon product reviews (`20,000` rows).
- **Bulk CSV Processing**: Drag-and-drop CSV upload (up to 50,000 rows), schema auto-detection, chunked SQLite persistence, batch status tracking, and formula-injection-safe CSV export.
- **Analytics Dashboard & History**: Interactive Chart.js visualizations (30-day sentiment trend, class distribution, top products), searchable/filterable review archive, and slide-over inspection drawer.
- **Model Performance View**: Held-out test accuracy, macro precision/recall/F1, 3×3 confusion matrix, per-class metrics, and top weighted TF-IDF features.
- **Authentication & Security**: `Flask-Login` sessions, `Werkzeug` password hashing, `Flask-WTF` CSRF protection, SQLite foreign-key enforcement (`PRAGMA foreign_keys=ON`), and strict per-user data isolation.

---

## Local Setup

### 1. Create & Activate Virtual Environment

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip setuptools wheel
pip install -r requirements.txt
```

### 2. Configure Environment Variables

Copy `.env.example` to `.env` and set a strong `SECRET_KEY`:

```powershell
Copy-Item .env.example .env
```

### 3. Train the Custom ML Model (if `ml/artifacts/model.joblib` is not already present)

```powershell
python ml/train.py --data ml/data/reviews_dataset.csv
```

### 4. Initialize / Verify SQLite Database

```powershell
flask db upgrade
flask init-db
```

*(If your existing SQLite database already has tables from `flask init-db`, run `flask db stamp head` instead of `upgrade`.)*

### 5. Run the Application

```powershell
python run.py
```

Open `http://127.0.0.1:5000` in your browser.

---

## Running Tests

```powershell
pytest -v
```

---

## Production Serving

```powershell
# Windows
waitress-serve --host=0.0.0.0 --port=8000 wsgi:app

# Linux
gunicorn -w 4 -b 0.0.0.0:8000 wsgi:app
```
