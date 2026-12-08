"""Domain reputation feature: the share of phishing URLs seen for each registered domain.

The map is a form of target encoding, so it must be learned from training labels only.
Building it from the whole dataset before splitting (as earlier versions did) leaks
validation and test labels into the features and inflates every reported score.

The map is saved inside the model file so the API applies the same values at serving time.
"""
import tldextract
import pandas as pd

# Domains with fewer training URLs than this get no reputation value (neutral 0.5).
# It also bounds how much a training URL's own label can shift its domain's value (at most 1/50).
MIN_COUNT = 50
NEUTRAL = 0.5


def registered_domain(url: str) -> str:
    """Registered domain of a URL (e.g. 'paypal.co.uk'), or '' if it cannot be parsed."""
    try:
        ext = tldextract.extract(str(url))
    except Exception:
        return ''
    # tldextract >= 5.3 renamed `registered_domain`; support both.
    value = getattr(ext, 'top_domain_under_public_suffix', None)
    if value is None:
        value = ext.registered_domain
    return value or ''


def build_reputation_map(urls, labels, min_count: int = MIN_COUNT) -> dict:
    """Map registered domain -> fraction of phishing URLs (label 1), from training data only."""
    df = pd.DataFrame({'domain': [registered_domain(u) for u in urls], 'label': list(labels)})
    df = df[df['domain'] != '']
    stats = df.groupby('domain')['label'].agg(['mean', 'count'])
    stats = stats[stats['count'] >= min_count]
    return {domain: float(mean) for domain, mean in stats['mean'].items()}
