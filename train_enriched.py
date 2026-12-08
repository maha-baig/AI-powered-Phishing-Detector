import os
from pathlib import Path
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix
from train_combined import prepare_data, save_model, SEED


def main():
    # Enrichment makes live WHOIS, TLS and HTTP requests to every URL, so this run uses a
    # small balanced sample. Only run it where contacting the listed URLs is acceptable.
    os.environ['USE_ENRICH'] = '1'
    base = Path(__file__).resolve().parent
    d = prepare_data(base, max_per_class=200)

    clf = RandomForestClassifier(n_estimators=200, random_state=SEED, n_jobs=-1, class_weight={0: 2, 1: 1})
    clf.fit(d.X_train, d.y_train)

    preds = clf.predict(d.X_test)
    print('\nTest classification report (enriched small sample, threshold 0.5):')
    print(classification_report(d.y_test, preds))
    print('Confusion matrix:')
    print(confusion_matrix(d.y_test, preds))

    save_model(base / 'models' / 'combined_model_enriched.joblib', clf, d.X_train.columns, d.reputation_map)


if __name__ == '__main__':
    main()
