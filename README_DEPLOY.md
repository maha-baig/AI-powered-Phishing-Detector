Deployment guide — Website

This guide explains how to deploy the phishing scanner as a website backed by a Flask API. No browser extension is required; the dashboard UI is served at `/`.

1. Overview

- Host a containerized Flask app exposing:
  - Website at `/` (dashboard)
  - API at `GET /predict?url=...`
  - Health endpoints: `/health`, `/version`, `/logs`, `/examples`
- Use HTTPS in production (Cloud Run, Railway, Render, AWS, etc. provide TLS).

2. Quick local test

```powershell
# build
docker build -t phishing-detector:local .
# run
docker run --rm -p 5000:5000 -e USE_ENRICH=0 phishing-detector:local
# open site
Start-Process http://localhost:5000/
```

3. Deploying (examples)

- Google Cloud Run:
  - Build and push:
    ```powershell
    $PROJECT = 'your-gcp-project'
    gcloud config set project $PROJECT
    gcloud builds submit --tag gcr.io/$PROJECT/phishing-detector:latest .
    ```
  - Deploy:
    ```powershell
    gcloud run deploy phishing-detector `
      --image gcr.io/$PROJECT/phishing-detector:latest `
      --platform managed `
      --region us-central1 `
      --allow-unauthenticated `
      --set-env-vars=USE_ENRICH=0,API_KEY=your_api_key_here
    ```
- Railway / Render:
  - Create service, connect repository, use Dockerfile build, expose port `5000`. Use the provided HTTPS domain.

4. Security and operations

- Set `API_KEY` environment variable to require `X-API-Key` or `Authorization: Bearer <key>`.
- Rate limit public endpoints.
- Persist logs if desired (currently `logs/predictions.csv` in container).

5. Optional search enrichment

- Set `BING_API_KEY` to enable `/examples` using Bing Web Search API.
- Without a key, `/examples` returns matches from recent logs only.

6. Notes

- The default model is an sklearn classifier stored via joblib; the app picks the best available model file in `models/`.
- For enriched training, outbound WHOIS/TLS/HTTP may be needed; set `USE_ENRICH=0` if blocked.
