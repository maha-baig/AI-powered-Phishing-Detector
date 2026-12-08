import os
from collections import namedtuple
from pathlib import Path
import pandas as pd
import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, confusion_matrix
from features import url_to_dataframe, set_domain_reputation_map
from reputation import build_reputation_map

SEED = 42

# Labelled CSVs are read from data/ (or the folder named by the DATA_DIR environment variable).
DATA_DIR_ENV = 'DATA_DIR'
DEFAULT_DATA_DIR = 'data'


def data_dir(base: Path) -> Path:
    return Path(os.environ.get(DATA_DIR_ENV) or base / DEFAULT_DATA_DIR)


def find_csv_paths(base_path: Path):
    return sorted(p for p in base_path.rglob('*.csv'))


def find_url_column(df: pd.DataFrame):
    for col in df.columns:
        if 'url' == col.lower() or 'url' in col.lower():
            return col
    return None


def find_label_column(df: pd.DataFrame):
    candidates = ['label', 'classlabel', 'class', 'status', 'phish', 'labelled', 'labelled_status']
    for col in df.columns:
        if col.lower() in candidates:
            return col
    # fallback: last column if it looks like labels
    last = df.columns[-1]
    return last


def normalize_label(val):
    if pd.isna(val):
        return None
    if isinstance(val, str):
        s = val.strip().lower()
        if s in ('phishing', 'phish', 'malicious', '1', 'true', 't', 'y', 'yes'):
            return 1
        if s in ('legitimate', 'legit', 'benign', '0', 'false', 'f', 'n', 'no'):
            return 0
        # numeric-like string
        try:
            iv = int(float(s))
            return 1 if iv != 0 else 0
        except Exception:
            return None
    try:
        iv = int(float(val))
        return 1 if iv != 0 else 0
    except Exception:
        return None


def load_and_extract(csv_paths):
    """Read every CSV and return one DataFrame of (url, label), label 1 = phishing."""
    rows = []
    for p in csv_paths:
        try:
            df = pd.read_csv(p, low_memory=False)
        except Exception as e:
            print(f'Failed to read {p}: {e}')
            continue
        url_col = find_url_column(df)
        if url_col is None:
            print(f'Skipping {p} — no URL column found')
            continue
        label_col = find_label_column(df)
        print(f'Processing {p.name}: url_col={url_col}, label_col={label_col}')
        for _, r in df[[url_col, label_col]].iterrows():
            url = r[url_col]
            lab = normalize_label(r[label_col])
            if pd.isna(url) or lab is None:
                continue
            rows.append((str(url), int(lab)))
    if not rows:
        return pd.DataFrame(columns=['url', 'label'])
    return pd.DataFrame(rows, columns=['url', 'label'])


def balance_dataframe(df: pd.DataFrame):
    counts = df['label'].value_counts()
    if len(counts) < 2:
        return df
    min_count = counts.min()
    parts = []
    for lbl in counts.index:
        sub = df[df['label'] == lbl]
        parts.append(sub.sample(min_count, random_state=SEED))
    return pd.concat(parts).sample(frac=1, random_state=SEED).reset_index(drop=True)


def split_urls(df: pd.DataFrame):
    """Stratified 60/20/20 split into train, validation (model and threshold choice) and test."""
    train, rest = train_test_split(df, test_size=0.4, random_state=SEED, stratify=df['label'])
    val, test = train_test_split(rest, test_size=0.5, random_state=SEED, stratify=rest['label'])
    return train.reset_index(drop=True), val.reset_index(drop=True), test.reset_index(drop=True)


Data = namedtuple('Data', 'urls_train urls_val urls_test X_train X_val X_test y_train y_val y_test reputation_map')


def prepare_data(base: Path, max_per_class=None, reputation_map=None) -> Data:
    """Load, deduplicate, balance and split the labelled URLs, then extract features.

    The domain-reputation map is built from the training split only, or taken from
    `reputation_map` (the one saved with a model), so no validation or test label
    reaches the features. Validation is for choosing models and thresholds; test is
    only for the final report.
    """
    csvs = find_csv_paths(data_dir(base))
    print(f'Found {len(csvs)} CSV file(s) in {data_dir(base)}')
    df = load_and_extract(csvs)
    if df.empty:
        raise SystemExit(f'No labelled URLs found. Put CSVs with URL and label columns in {data_dir(base)}.')
    df = df.drop_duplicates(subset=['url']).reset_index(drop=True)
    df = balance_dataframe(df)
    if max_per_class:
        df = pd.concat(
            [part.sample(min(len(part), max_per_class), random_state=SEED) for _, part in df.groupby('label')],
            ignore_index=True,
        )
    print('Balanced class counts:', df['label'].value_counts().to_dict())

    train, val, test = split_urls(df)
    if reputation_map is None:
        reputation_map = build_reputation_map(train['url'], train['label'])
    print(f'Reputation map: {len(reputation_map)} domains (from the training split)')
    set_domain_reputation_map(reputation_map)

    return Data(
        urls_train=train['url'].tolist(), urls_val=val['url'].tolist(), urls_test=test['url'].tolist(),
        X_train=url_to_dataframe(train['url'].tolist()),
        X_val=url_to_dataframe(val['url'].tolist()),
        X_test=url_to_dataframe(test['url'].tolist()),
        y_train=train['label'].values, y_val=val['label'].values, y_test=test['label'].values,
        reputation_map=reputation_map,
    )


def save_model(path: Path, clf, feature_columns, reputation_map):
    """Save the model with its feature order and the reputation map the API must apply."""
    path.parent.mkdir(exist_ok=True)
    joblib.dump({'model': clf, 'feature_columns': list(feature_columns), 'reputation_map': reputation_map}, path)
    print(f'Model saved to {path}')


def main():
    base = Path(__file__).resolve().parent
    d = prepare_data(base)

    clf = RandomForestClassifier(n_estimators=200, random_state=SEED, n_jobs=-1)
    clf.fit(d.X_train, d.y_train)

    preds = clf.predict(d.X_test)
    print('\nTest classification report (threshold 0.5):')
    print(classification_report(d.y_test, preds))
    print('Confusion matrix:')
    print(confusion_matrix(d.y_test, preds))

    save_model(base / 'models' / 'combined_model.joblib', clf, d.X_train.columns, d.reputation_map)


if __name__ == '__main__':
    main()
