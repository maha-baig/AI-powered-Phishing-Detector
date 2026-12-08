import joblib
from pathlib import Path
import numpy as np
from train_combined import prepare_data
from app import MODEL_PATH


def main():
    base = Path(__file__).resolve().parent

    # Analyse the same model the API would serve
    model_path = Path(MODEL_PATH)
    if not model_path.exists():
        raise SystemExit('No model found in models/. Train one first.')
    print('Loading model from', model_path)
    data = joblib.load(model_path)
    clf, cols = data['model'], data['feature_columns']
    threshold = data.get('threshold', 0.5)

    d = prepare_data(base, reputation_map=data.get('reputation_map'))

    # Error analysis on the validation split, so the test split stays untouched
    X, y, urls = d.X_val[cols], d.y_val, d.urls_val
    proba = clf.predict_proba(X)[:, 1]
    preds = (proba >= threshold).astype(int)

    fp_idx = np.where((y == 0) & (preds == 1))[0]
    fn_idx = np.where((y == 1) & (preds == 0))[0]
    print(f'Validation at threshold {threshold}: false positives {len(fp_idx)}, false negatives {len(fn_idx)}')

    print('\nSample false positives (legitimate predicted phishing):')
    for i in fp_idx[:10]:
        print(f'- URL: {urls[i]}')
        print(f'  prob={proba[i]:.3f} feats={{')
        for c, v in zip(cols, X.iloc[i]):
            print(f'    {c}: {v}')
        print('  }')

    try:
        fi = sorted(zip(cols, clf.feature_importances_), key=lambda x: x[1], reverse=True)
        print('\nTop feature importances:')
        for f, imp in fi[:10]:
            print(f'  {f}: {imp:.4f}')
    except Exception as e:
        print('Could not read feature importances:', e)


if __name__ == '__main__':
    main()
