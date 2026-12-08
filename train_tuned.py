from pathlib import Path
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix, recall_score
from train_combined import prepare_data, save_model, SEED


def rates(clf, X, y, threshold=0.5):
    """False-positive rate and recall at a probability threshold."""
    preds = (clf.predict_proba(X)[:, 1] >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, preds, labels=[0, 1]).ravel()
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 1.0
    return fpr, recall_score(y, preds, zero_division=0)


def main():
    base = Path(__file__).resolve().parent
    d = prepare_data(base)

    # Strategy A: drop 'has_https' feature
    no_https = [c for c in d.X_train.columns if c != 'has_https']

    candidates = [
        ('baseline', RandomForestClassifier(n_estimators=200, random_state=SEED, n_jobs=-1), list(d.X_train.columns)),
        ('no_https', RandomForestClassifier(n_estimators=200, random_state=SEED, n_jobs=-1), no_https),
        # class_weight penalising false positives (class 0 weighted higher)
        ('weighted_0_2_1', RandomForestClassifier(n_estimators=200, random_state=SEED, n_jobs=-1, class_weight={0: 2, 1: 1}), list(d.X_train.columns)),
    ]

    # Choose on the validation split: lowest FPR, then highest recall. The test split is not used for choosing.
    best, best_score = None, None
    for name, clf, cols in candidates:
        clf.fit(d.X_train[cols], d.y_train)
        fpr, recall = rates(clf, d.X_val[cols], d.y_val)
        print(f'{name}: validation fpr={fpr:.4f}, recall={recall:.4f}')
        score = (-fpr, recall)
        if best is None or score > best_score:
            best, best_score = (name, clf, cols), score

    name, clf, cols = best
    print('Selected on validation:', name)
    preds = clf.predict(d.X_test[cols])
    print('\nTest classification report for the selected model (threshold 0.5):')
    print(classification_report(d.y_test, preds))
    print('Confusion matrix:')
    print(confusion_matrix(d.y_test, preds))

    save_model(base / 'models' / 'combined_model_tuned.joblib', clf, cols, d.reputation_map)


if __name__ == '__main__':
    main()
