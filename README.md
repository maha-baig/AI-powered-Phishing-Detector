# AI-Powered Phishing Detector

[![CI](https://github.com/maha-baig/AI-powered-Phishing-Detector/actions/workflows/ci.yml/badge.svg)](https://github.com/maha-baig/AI-powered-Phishing-Detector/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

A machine-learning classifier that scores URLs as phishing or legitimate, served by a Flask API with a small web dashboard.

## How it works

**URL features** (`features.py`), computed from the URL string alone:

- length, `@` in the URL, HTTPS or not, number of subdomains, IP address as host, `-` or digits in the domain
- phishing keywords (`login`, `verify`, `account`, ...)
- punycode (`xn--`) labels and common homoglyph sequences (`rn` for `m`, `0o`, `vv`, ...)
- brand names in a subdomain of an unrelated registered domain (for example `paypal.example.com`)

**Domain reputation** (`reputation.py`): the share of phishing URLs seen for each registered domain with at least 50 training URLs; unknown domains get a neutral 0.5. It is learned from the training split only and saved inside the model file, so the API applies exactly the values the model was trained with.

**Optional enrichment** (`enrichment.py`, `USE_ENRICH=1`, training only): WHOIS domain age, TLS certificate expiry and issuer, and whether the page has a password form, fetched concurrently with a disk cache. It contacts every URL in the dataset, so run it only where that is acceptable. The API does not compute these features at request time (it would have to fetch arbitrary user-supplied URLs), so it does not serve the enriched model by default.

**Model**: random forests (scikit-learn). `train_tuned.py` compares a baseline, a model without `has_https`, and a model that weights legitimate URLs double, and keeps the one with the lowest false-positive rate on the validation split.

## Evaluation protocol

1. Read every CSV in `data/`, normalise labels (1 = phishing), drop duplicate URLs and balance the classes.
2. Split 60 / 20 / 20 into train, validation and test (stratified, seed 42).
3. Build the domain-reputation map from the **training** split only.
4. Choose the model and the decision threshold on the **validation** split: the threshold with the lowest false-positive rate whose recall is at least 0.88 (`choose_threshold.py`).
5. Report precision, recall and false-positive rate once on the **test** split (`models/metrics.json`).

> **Correction (Dec 2026).** Earlier versions built the reputation map from the whole dataset before splitting, which leaked test labels into a feature, and chose the model and threshold on the test split. Scores from those versions were inflated; none were published. The API also never loaded the reputation map, so at serving time the feature was always 0.5. All three issues are fixed.

**Results:** not published yet. The datasets used during development are not included in this repository; results will be added with the dataset source once a run on a public, licensed dataset is complete.

**Limitations**

- The split is by URL, so the same registered domain can appear in both training and test. This does not measure how well the model handles brand-new phishing domains; a split grouped by domain would.
- Reputation only helps for domains seen at least 50 times in training.
- The served model uses URL-string features only.

## Setup (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Data

Put one or more CSV files in `data/` (or set `DATA_DIR`). Each needs a URL column (any column whose name contains `url`) and a label column named `label`, `class`, `status`, `phish` or similar, with values such as `phishing`/`legitimate`, `1`/`0` or `malicious`/`benign`. Datasets are not redistributed here; public labelled sets include PhishTank exports and phishing URL datasets on Mendeley Data and Kaggle (check each licence).

## Train

```powershell
python train_tuned.py        # train candidates, choose one on validation -> models/combined_model_tuned.joblib
python choose_threshold.py   # choose the threshold on validation, report test -> models/metrics.json
python analyze_model.py      # false positives on validation and feature importances
```

Other scripts: `train_combined.py` (single baseline), `train_reputation.py` (weighted model), `train_enriched.py` (enriched features on a 200-per-class sample). `python train.py` with no data trains on a tiny synthetic set for smoke tests only.

## Run the API

```powershell
python app.py   # http://localhost:5000
```

The API serves `MODEL_FILE` from `models/` if set, otherwise the first that exists of `combined_model_tuned.joblib`, `combined_model_reputation.joblib`, `combined_model.joblib`, `model.joblib`. The threshold comes from the model file (set by `choose_threshold.py`), then `models/threshold.txt`, then 0.5.

| Endpoint | API key* | Returns |
|---|---|---|
| `GET /predict?url=...` | yes | `probability_phishing` and `label`; appends the request to `logs/predictions.csv` (JSON lines) |
| `GET /logs?n=100` | yes | the last `n` logged predictions |
| `GET /examples?url=...&n=5` | yes | logged URLs from the same registered domain (or Bing Web Search results if `BING_API_KEY` is set; Microsoft retired the Bing Search APIs in August 2025) |
| `GET /health`, `GET /status` | no | service and model status |
| `GET /version`, `GET /meta` | no | model file name and threshold |
| `GET /`, `GET /dashboard/` | no | web dashboard |

\* Only when the `API_KEY` environment variable is set; send it as `X-API-Key` or `Authorization: Bearer <key>`.

## Docker

```powershell
docker build -t phishing-detector .
docker run --rm -p 5000:5000 -e API_KEY=change-me phishing-detector
```

The image runs the API with gunicorn and includes whatever models are in `models/` at build time. See [README_DEPLOY.md](README_DEPLOY.md) for Cloud Run, Railway and Render.

## Security notes

- Set `API_KEY` and serve over HTTPS before exposing the API.
- There is no rate limiting, and CORS allows all origins; put the API behind a gateway that limits both if it is public.
- `logs/predictions.csv` stores every submitted URL, which can include personal data; set a retention period.
- Report vulnerabilities as described in [SECURITY.md](SECURITY.md).

## License

MIT
