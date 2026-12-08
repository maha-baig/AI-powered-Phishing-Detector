import json
import joblib
from pathlib import Path
import numpy as np
from sklearn.metrics import confusion_matrix, precision_score, recall_score
from train_combined import prepare_data

MIN_RECALL = 0.88


def rates_at(proba, y, t):
    preds = (proba >= t).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, preds, labels=[0, 1]).ravel()
    return {
        'threshold': round(float(t), 2),
        'precision': float(precision_score(y, preds, zero_division=0)),
        'recall': float(recall_score(y, preds, zero_division=0)),
        'fpr': float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0,
        'tp': int(tp), 'fp': int(fp), 'tn': int(tn), 'fn': int(fn),
    }


def _middle(rows):
    """Middle of a run of equally good thresholds, so a flat region does not pick its edge."""
    rows = sorted(rows, key=lambda r: r['threshold'])
    return rows[len(rows) // 2]


def find_best_threshold(proba, y, min_recall=MIN_RECALL):
    """Lowest false-positive rate whose recall is at least min_recall; else best recall - FPR."""
    grid = [rates_at(proba, y, t) for t in np.linspace(0.0, 1.0, 101)]
    ok = [r for r in grid if r['recall'] >= min_recall]
    if ok:
        # lowest FPR, then highest recall; ties resolved to the middle threshold
        best = min((r['fpr'], -r['recall']) for r in ok)
        return _middle([r for r in ok if (r['fpr'], -r['recall']) == best])
    best = max(r['recall'] - r['fpr'] for r in grid)
    return _middle([r for r in grid if r['recall'] - r['fpr'] == best])


def main():
    base = Path(__file__).resolve().parent
    model_path = base / 'models' / 'combined_model_tuned.joblib'
    print('Loading tuned model from', model_path)
    data = joblib.load(model_path)
    clf, cols = data['model'], data['feature_columns']

    # Same split and the reputation map saved with the model
    d = prepare_data(base, reputation_map=data.get('reputation_map'))

    # Choose on validation only
    val = find_best_threshold(clf.predict_proba(d.X_val[cols])[:, 1], d.y_val)
    print(f'Chosen on validation (min recall {MIN_RECALL}):', val)

    # Report once on the held-out test split
    test = rates_at(clf.predict_proba(d.X_test[cols])[:, 1], d.y_test, val['threshold'])
    print('Test at that threshold:', test)

    data['threshold'] = val['threshold']
    joblib.dump(data, model_path)
    (base / 'models' / 'threshold.txt').write_text(str(val['threshold']))
    summary = {'min_recall': MIN_RECALL, 'validation': val, 'test': test,
               'n_train': len(d.y_train), 'n_val': len(d.y_val), 'n_test': len(d.y_test)}
    (base / 'models' / 'metrics.json').write_text(json.dumps(summary, indent=2))
    print('Saved threshold into the model file, models/threshold.txt and models/metrics.json')


if __name__ == '__main__':
    main()
