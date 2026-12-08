from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import joblib
import os
import pandas as pd
from features import extract_features, set_domain_reputation_map
from pathlib import Path
import json
import datetime
import requests
from urllib.parse import urlparse
from reputation import registered_domain

APP = Flask(__name__)
CORS(APP)

# Model choice: MODEL_FILE (a file name in models/) if set, else the first that exists below.
# The tuned model comes first because choose_threshold.py sets its threshold.
# combined_model_enriched.joblib is not served by default: the API does not compute the
# WHOIS/TLS/HTML enrichment features at request time (that would mean fetching arbitrary
# user-supplied URLs from the server), so that model would only ever see placeholder values.
BASE_DIR = Path(__file__).resolve().parent
MODEL_CANDIDATES = ('combined_model_tuned.joblib', 'combined_model_reputation.joblib', 'combined_model.joblib', 'model.joblib')
MODEL_PATH = None
if os.environ.get('MODEL_FILE'):
    MODEL_PATH = str(BASE_DIR / 'models' / Path(os.environ['MODEL_FILE']).name)
else:
    for candidate in MODEL_CANDIDATES:
        p = BASE_DIR / 'models' / candidate
        if p.exists():
            MODEL_PATH = str(p)
            break
if MODEL_PATH is None:
    MODEL_PATH = str(BASE_DIR / 'models' / MODEL_CANDIDATES[0])

DEFAULT_THRESHOLD = 0.5


def _threshold_file():
    """Threshold from models/threshold.txt (older models without one stored), else None."""
    try:
        thresh_path = BASE_DIR / 'models' / 'threshold.txt'
        if thresh_path.exists():
            return float(thresh_path.read_text().strip())
    except Exception as e:
        print('Could not read threshold file:', e)
    return None


def load_model():
    """Load the model, its feature order, its training-split reputation map and its threshold."""
    if not os.path.exists(MODEL_PATH):
        raise FileNotFoundError(f'Model not found at {MODEL_PATH}. Train one first (see README).')
    data = joblib.load(MODEL_PATH)
    # Apply the same domain-reputation values the model was trained with (None = all neutral).
    set_domain_reputation_map(data.get('reputation_map'))
    threshold = data.get('threshold')
    if threshold is None:
        threshold = _threshold_file()
    if threshold is None:
        threshold = DEFAULT_THRESHOLD
    print(f'Loaded {MODEL_PATH} (threshold {threshold})')
    return data['model'], data.get('feature_columns', None), float(threshold)


MODEL, FEATURE_COLUMNS, THRESHOLD = None, None, DEFAULT_THRESHOLD


# Flask 3.x removed `before_first_request`; load model at import time so it's ready.
try:
    MODEL, FEATURE_COLUMNS, THRESHOLD = load_model()
except FileNotFoundError as e:
    print(f'Warning: {e}')

# track model file modification time and reload on change (development convenience)
_MODEL_MTIME = None
try:
    _MODEL_MTIME = Path(MODEL_PATH).stat().st_mtime
except Exception:
    _MODEL_MTIME = None


def _reload_model_if_changed():
    global MODEL, FEATURE_COLUMNS, THRESHOLD, _MODEL_MTIME
    try:
        mtime = Path(MODEL_PATH).stat().st_mtime
        if _MODEL_MTIME is None or mtime > _MODEL_MTIME:
            print('Model file changed; reloading model from', MODEL_PATH)
            MODEL, FEATURE_COLUMNS, THRESHOLD = load_model()
            _MODEL_MTIME = mtime
    except Exception:
        pass


def _check_api_key():
    """If API_KEY env var is set, require clients to send it in X-API-Key or Authorization Bearer."""
    expected = os.environ.get('API_KEY', '')
    if not expected:
        return True
    # check header
    key = request.headers.get('X-API-Key') or ''
    if not key:
        auth = request.headers.get('Authorization', '')
        if auth.lower().startswith('bearer '):
            key = auth.split(' ', 1)[1].strip()
    return key == expected


@APP.route('/predict', methods=['GET'])
def predict():
    if not _check_api_key():
        return jsonify({'error': 'missing or invalid API key'}), 401
    url = request.args.get('url')
    if not url:
        return jsonify({'error': 'missing url parameter'}), 400
    _reload_model_if_changed()
    if MODEL is None:
        return jsonify({'error': 'model not loaded. Train a model first (see README)'}), 503
    feats = extract_features(url)
    # keep the training feature order and names
    cols = FEATURE_COLUMNS or sorted(feats.keys())
    proba = MODEL.predict_proba(pd.DataFrame([[feats[c] for c in cols]], columns=cols))[0][1]
    label = int(proba >= THRESHOLD)
    # append to local predictions log for later analysis
    try:
        logs_dir = BASE_DIR / 'logs'
        logs_dir.mkdir(exist_ok=True)
        log_path = logs_dir / 'predictions.csv'
        entry = {
            'timestamp': datetime.datetime.utcnow().isoformat(),
            'url': url,
            'probability': float(proba),
            'label': int(label),
            'features': feats
        }
        # append JSON lines to avoid CSV escaping issues
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(entry) + '\n')
    except Exception:
        pass
    return jsonify({'url': url, 'probability_phishing': float(proba), 'label': label})



@APP.route('/logs', methods=['GET'])
def get_logs():
    if not _check_api_key():
        return jsonify({'error': 'missing or invalid API key'}), 401
    # return last N log entries
    try:
        n = int(request.args.get('n', '100'))
    except Exception:
        n = 100
    log_path = BASE_DIR / 'logs' / 'predictions.csv'
    if not log_path.exists():
        return jsonify([])
    out = []
    try:
        with open(log_path, 'r', encoding='utf-8') as f:
            lines = f.read().strip().splitlines()
        for line in lines[-n:]:
            try:
                out.append(json.loads(line))
            except Exception:
                continue
    except Exception:
        return jsonify({'error': 'could not read logs'}), 500
    return jsonify(out)


@APP.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok', 'model_loaded': MODEL is not None})


@APP.route('/version', methods=['GET'])
def version():
    """Return service metadata: model file, threshold, and status."""
    model_file = None
    try:
        model_file = Path(MODEL_PATH).name if MODEL_PATH else None
    except Exception:
        model_file = None
    return jsonify({
        'service': 'PhishGuard API',
        'model_file': model_file,
        'threshold': THRESHOLD,
        'model_loaded': MODEL is not None,
        'timestamp': datetime.datetime.utcnow().isoformat() + 'Z'
    })


@APP.route('/meta', methods=['GET'])
def meta():
    """Compatibility alias for /version returning a compact metadata object."""
    resp = {
        'service': 'PhishGuard API',
        'model_file': Path(MODEL_PATH).name if MODEL_PATH else None,
        'threshold': THRESHOLD,
        'model_loaded': MODEL is not None,
    }
    return jsonify(resp)


@APP.route('/status', methods=['GET'])
def status():
    """Compatibility alias for /health returning service status."""
    return jsonify({'ok': True, 'model_loaded': MODEL is not None})


@APP.route('/examples', methods=['GET'])
def examples():
    """Return example pages related to the provided URL.
    If BING_API_KEY is set in env, use Bing Web Search API. Otherwise, fallback to searching local logs for similar domains/paths.
    """
    if not _check_api_key():
        return jsonify({'error': 'missing or invalid API key'}), 401
    url = request.args.get('url')
    if not url:
        return jsonify({'error': 'missing url parameter'}), 400
    n = int(request.args.get('n', '5'))

    # Try Bing Web Search if API key provided
    bing_key = os.environ.get('BING_API_KEY', '')
    query = request.args.get('q') or url
    results = []
    if bing_key:
        try:
            bing_url = 'https://api.bing.microsoft.com/v7.0/search'
            headers = {'Ocp-Apim-Subscription-Key': bing_key}
            params = {'q': query, 'count': n}
            r = requests.get(bing_url, headers=headers, params=params, timeout=8)
            r.raise_for_status()
            data = r.json()
            web = data.get('webPages', {}).get('value', [])
            for w in web[:n]:
                results.append({'name': w.get('name'), 'url': w.get('url'), 'snippet': w.get('snippet')})
            return jsonify(results)
        except Exception:
            # fall through to logs fallback
            results = []

    # Fallback: search local logs for similar registered domain or path matches
    try:
        parsed = urlparse(url)
        reg = registered_domain(url)
    except Exception:
        parsed = None
        reg = ''

    log_path = BASE_DIR / 'logs' / 'predictions.csv'
    if not log_path.exists():
        return jsonify(results)

    try:
        with open(log_path, 'r', encoding='utf-8') as f:
            lines = f.read().splitlines()
        # scan lines for same registered domain or containing URL fragments
        matches = []
        for line in reversed(lines):
            try:
                j = json.loads(line)
            except Exception:
                continue
            u = j.get('url', '')
            if not u:
                continue
            try:
                ureg = registered_domain(u)
            except Exception:
                ureg = ''
            if reg and ureg and reg == ureg:
                matches.append({'url': u, 'probability': j.get('probability'), 'snippet': ''})
            elif parsed and parsed.netloc and parsed.netloc in u:
                matches.append({'url': u, 'probability': j.get('probability'), 'snippet': ''})
            if len(matches) >= n:
                break
        return jsonify(matches[:n])
    except Exception:
        return jsonify(results)



@APP.route('/')
def home():
    return dashboard_index()

@APP.route('/dashboard/')
def dashboard_index():
    dash_dir = BASE_DIR / 'dashboard'
    index_path = dash_dir / 'index.html'
    if index_path.exists():
        return send_from_directory(str(dash_dir), 'index.html')
    return jsonify({'error': 'dashboard not found'}), 404


@APP.route('/dashboard/<path:path>')
def dashboard_files(path):
    dash_dir = BASE_DIR / 'dashboard'
    return send_from_directory(str(dash_dir), path)


if __name__ == '__main__':
    # Run without the Werkzeug reloader to avoid double-spawn in background terminals
    APP.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)
