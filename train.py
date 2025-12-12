import argparse
import os
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, confusion_matrix
from features import url_to_dataframe


def generate_synthetic(n=500):
    legit = [
        'https://www.google.com/search?q=test',
        'https://github.com/user/repo',
        'https://login.microsoftonline.com',
        'https://www.amazon.com/dp/B08',
    ]
    phish = [
        'http://secure-login-paypal.example.com/confirm',
        'http://verify-bank.example.net/login',
        'http://192.0.2.123/confirm',
        'http://paypal-login.example.com/secure',
    ]
    urls = []
    labels = []
    import random
    for _ in range(n):
        if random.random() < 0.5:
            urls.append(random.choice(legit))
            labels.append(0)
        else:
            urls.append(random.choice(phish))
            labels.append(1)
    return pd.DataFrame({'url': urls, 'label': labels})


def load_dataset(path):
    df = pd.read_csv(path)
    if 'url' not in df.columns or 'label' not in df.columns:
        raise ValueError('CSV must have `url` and `label` columns')
    return df[['url', 'label']]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', help='Path to CSV with columns url,label', default=None)
    parser.add_argument('--out', help='Model output path', default='models/model.joblib')
    args = parser.parse_args()

    if args.data and os.path.exists(args.data):
        df = load_dataset(args.data)
    else:
        print('No data provided or not found; generating small synthetic dataset for demo')
        df = generate_synthetic(1000)

    X = url_to_dataframe(df['url'].tolist())
    y = df['label'].values

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    clf = RandomForestClassifier(n_estimators=100, random_state=42)
    clf.fit(X_train, y_train)

    preds = clf.predict(X_test)
    probs = clf.predict_proba(X_test)[:, 1]

    print('\nClassification report:')
    print(classification_report(y_test, preds))
    print('Confusion matrix:')
    print(confusion_matrix(y_test, preds))

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    joblib.dump({'model': clf, 'feature_columns': list(X.columns)}, args.out)
    print(f'Model saved to {args.out}')


if __name__ == '__main__':
    main()
