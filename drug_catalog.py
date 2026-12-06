"""Search source-linked medicine names independently of public-company selection."""
import gzip
import json
import unicodedata
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).parent / 'data'


def normalize_name(name):
    name = unicodedata.normalize('NFKC', name).casefold()
    return ' '.join(''.join(char if char.isalnum() else ' ' for char in name).split())


@lru_cache(maxsize=1)
def catalog():
    records = []
    for filename in ('drug_catalog_sales.json', 'drug_catalog_extra.json'):
        records.extend(json.loads((DATA_DIR / filename).read_text(encoding='utf-8')))
    with gzip.open(DATA_DIR / 'drug_catalog_fda.json.gz', mode='rt', encoding='utf-8') as source:
        records.extend(json.load(source))

    unique = {}
    for record in records:
        key = (
            normalize_name(record['brand']),
            tuple(sorted(normalize_name(name) for name in record['ingredients'])),
        )
        unique.setdefault(key, record)
    return tuple(unique.values())


def match_rank(record, query):
    brand = normalize_name(record['brand'])
    names = [normalize_name(name) for name in record['ingredients'] + record['aliases']]
    combined = normalize_name(' '.join(record['ingredients']))
    if brand == query:
        return 0
    if query in names or query == combined:
        return 1
    if any(name.startswith(query) for name in [brand, *names]):
        return 2
    if len(query.split()) > 1 and set(query.split()).issubset(combined.split()):
        return 3
    if any(query in name for name in [brand, *names]):
        return 4
    return None


def search_drugs(query, *, tickers=None):
    query = normalize_name(query)
    if len(query.replace(' ', '')) < 2:
        return []

    matches = []
    for record in catalog():
        if tickers is not None and record.get('ticker') not in tickers:
            continue
        rank = match_rank(record, query)
        if rank is not None:
            matches.append((rank, record))
    matches.sort(key=lambda match: (
        match[0], 'product' not in match[1], normalize_name(match[1]['brand']), match[1].get('ticker', ''),
    ))
    return [record for _, record in matches]


def sales_keys(records):
    return {(record['ticker'], record['product']) for record in records if 'product' in record}
