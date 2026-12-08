from pathlib import Path
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix
from train_combined import prepare_data, save_model, SEED


def main():
    base = Path(__file__).resolve().parent
    d = prepare_data(base)

    # Weighted model with the domain_reputation feature (map learned from the training split only)
    clf = RandomForestClassifier(n_estimators=200, random_state=SEED, n_jobs=-1, class_weight={0: 2, 1: 1})
    clf.fit(d.X_train, d.y_train)

    preds = clf.predict(d.X_test)
    print('\nTest classification report (threshold 0.5):')
    print(classification_report(d.y_test, preds))
    print('Confusion matrix:')
    print(confusion_matrix(d.y_test, preds))

    save_model(base / 'models' / 'combined_model_reputation.joblib', clf, d.X_train.columns, d.reputation_map)


if __name__ == '__main__':
    main()
