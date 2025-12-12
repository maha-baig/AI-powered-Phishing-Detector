# AI‑Powered Phishing Detector

[![CI](https://github.com/maha-baig/AI-powered-Phishing-Detector/actions/workflows/ci.yml/badge.svg)](https://github.com/maha-baig/AI-powered-Phishing-Detector/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Detect likely phishing URLs using a Python ML API plus a Chrome extension. Includes a simple dashboard and optional enrichment steps for reputation and age features.

**Highlights**

- Flask API exposes `GET /predict?url=...`
- Built-in web dashboard served at `/` for scanning URLs
- Training scripts for baseline and enriched models
- Dockerfile and deploy guide for hosting the API and dashboard

**Repo Structure**

- `app.py` — Flask API
- `features.py` — URL feature extraction
- `train*.py` — training scripts (baseline, tuned, reputation, enriched)
- `models/` — saved models (`*.joblib`) and `threshold.txt`
- `dashboard/` — simple static dashboard to check URLs
- `logs/` — API prediction logs (`predictions.csv`)
- `README_DEPLOY.md` — deployment guide with Docker and hosting notes

**Setup (PowerShell)**

- `python -m venv .venv`
- `.\.venv\Scripts\Activate.ps1`
- `pip install -r requirements.txt`

**Train a Model**

- Baseline: `python train.py`
- Tuned: `python train_tuned.py`
- Reputation‑based: `python train_reputation.py`
- Enriched: `python train_enriched.py`
- Outputs reside in `models/` (e.g., `combined_model_enriched.joblib`)

**Run the API**

- `python app.py`
- Default port `5000`
- Example: `http://localhost:5000/predict?url=https://example.com`

**API Endpoints**

- `GET /predict?url=...` — returns probability and label
- `GET /health` — health check
- `GET /examples` — optional examples using recent logs or Bing (see `README_DEPLOY.md`)

**Web Dashboard**

- After starting the API, open `http://localhost:5000/`
- The dashboard UI provides URL input and shows results and recent logs

**Dashboard**

- Open `dashboard/index.html`
- Type a URL to query the local API

**Datasets**

- For real evaluation, obtain labeled phishing datasets (PhishTank, Kaggle)
- Provide CSV with `url,label` to training scripts (e.g., `python train.py --data path\to.csv`)

**Deploy**

- See `README_DEPLOY.md` for Docker, Cloud Run, Railway/Render instructions
- The provided `Dockerfile` uses `gunicorn` with `app:APP`

**Security Notes**

- Host the API behind HTTPS
- Consider an API key and rate‑limiting
- Avoid committing large datasets and private keys
