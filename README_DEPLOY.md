Deployment guide — Phishing Detector

This document explains how to deploy the model API and publish the Chrome extension to the Chrome Web Store. It also includes local test steps.

1. Overview

- The extension calls an HTTPS API endpoint (GET /predict?url=...).
- You must host the API on a server with HTTPS (Cloud Run, Railway, Render, AWS, GCP, etc.).
- The extension is configured with the API endpoint via the popup UI (saves to `chrome.storage.sync`).

2. Quick local test (before publishing)

- Build and run the API locally (we provide a Dockerfile):

PowerShell commands:

```powershell
# build image
docker build -t phishing-detector:local .
# run container mapping 5000
docker run --rm -p 5000:5000 -e USE_ENRICH=0 phishing-detector:local
```

- In the extension popup, set API URL to `http://<host>:5000/predict` (for local testing the extension running in your browser must be allowed to call http endpoints — Chrome will block mixed-content if extension pages are loaded over https; prefer loading unpacked extension in developer mode).

3. Deploying the API (recommended: Cloud Run / Railway / Render)

- Use Dockerfile in repo root.
- Example: Google Cloud Run

  - Build and push image to Google Container Registry / Artifact Registry.
  - Deploy to Cloud Run, set concurrency and memory, enable HTTPS (Cloud Run provides TLS automatically).
  - Ensure `USE_ENRICH=0` or `1` as you prefer.

- Example: Railway / Render
  - Create a new service, connect repo, set Dockerfile build, and expose port 5000. Both platforms provide an HTTPS domain.

4. Securing and scaling

- Use HTTPS (Cloud Run / Render / Railway provide TLS automatically).
- Add authentication (API key) to avoid public abuse. If you add an API key, update the extension to include the key in requests.
- Add rate limiting and logging retention.

5. Chrome Web Store publishing steps

- Create a developer account (one-time fee) at the Chrome Web Store Developer Dashboard.
- Prepare assets:
  - A ZIP file with the extension directory contents (manifest.json, popup.html, popup.js, icons/)
  - At least one 128x128 icon (add to `extension/icons/` and reference in `manifest.json` if desired).
  - Screenshots (minimum recommended) and a privacy policy URL that explains what data you collect (we log requests in `logs/predictions.csv` — document this).
- Create a new item in the Dashboard, upload the ZIP, provide description, screenshots, privacy policy, and declare data use.
- Submit for review and follow up on any reviewer feedback.

6. Post-publish checklist

- Monitor API usage and errors.
- Rotate API keys and update extension if using keys.
- Provide a way for users to opt out of telemetry (we currently log predictions to `logs/predictions.csv`).

7. Notes and limitations

- The current ML model is an sklearn RandomForest saved with joblib. The API loads `models/combined_model_enriched.joblib` if present else falls back to other models.
- Full-enriched training requires outbound WHOIS/TLS/HTTP access. If the deployment environment blocks these calls, enable `USE_ENRICH=0`.

If you want, I can:

- Build and push a Docker image to Docker Hub (need credentials), or
- Generate step-by-step commands for Cloud Run / Railway deployment (I can prepare a `cloudrun.sh`), or
- Package the extension ZIP and prepare the assets for Chrome Web Store upload.

Which of these shall I do next?

---

Example Cloud Run commands (gcloud)

```powershell
# set project (one-time)
$PROJECT = 'your-gcp-project'
gcloud config set project $PROJECT

# build and submit image
gcloud builds submit --tag gcr.io/$PROJECT/phishing-detector:latest .

# deploy to Cloud Run (managed). Adjust region and env vars as needed.
gcloud run deploy phishing-detector --image gcr.io/$PROJECT/phishing-detector:latest --platform managed --region us-central1 --allow-unauthenticated --set-env-vars=USE_ENRICH=0,API_KEY=your_api_key_here
```

Notes:

- Set `API_KEY` environment variable on the host to require clients to provide the key in `X-API-Key` header or `Authorization: Bearer <key>`.
- Cloud Run provides HTTPS automatically; use the returned HTTPS URL in the extension popup.

Search enrichment (optional)

- The dashboard can fetch related example pages using the Bing Web Search API. To enable this, set the environment variable `BING_API_KEY` on your host (obtainable from Azure Cognitive Services / Bing Search APIs).
- If `BING_API_KEY` is not set, the `/examples` endpoint will fall back to scanning recent logs for matching registered domains and return those entries.

Example Cloud Run deploy (with Bing):

```powershell
gcloud run deploy phishing-detector --image gcr.io/$PROJECT/phishing-detector:latest --platform managed --region us-central1 --allow-unauthenticated --set-env-vars=USE_ENRICH=0,API_KEY=your_api_key_here,BING_API_KEY=your_bing_key_here
```

Note: Using the Bing API may incur costs depending on your subscription; keep the API key secret.
