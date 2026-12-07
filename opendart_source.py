"""Read company disclosures from the official OpenDART API."""
from __future__ import annotations

import io
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
import zlib
from datetime import date
from decimal import Decimal

import requests

API_URL = 'https://opendart.fss.or.kr/api/'
PROFILE_GUIDE = 'https://opendart.fss.or.kr/guide/detail.do?apiGrpCd=DS001&apiId=2019002'
RECEIPT_URL = 'https://dart.fss.or.kr/dsaf001/main.do?rcpNo='
MAX_REGISTRY_DOWNLOAD = 16 * 1024 * 1024
MAX_REGISTRY_XML = 96 * 1024 * 1024
PROFILE_FIELDS = (
    'corp_name', 'corp_name_eng', 'stock_name', 'stock_code', 'corp_cls',
    'ceo_nm', 'induty_code', 'est_dt', 'acc_mt', 'jurir_no', 'bizr_no',
)
INCOME_STATEMENTS = ('IS', 'CIS')
ANNUAL_ACCOUNTS = {
    'revenue': (INCOME_STATEMENTS, ('ifrs-full_Revenue', 'ifrs_Revenue')),
    'operating_profit': (
        INCOME_STATEMENTS,
        ('dart_OperatingIncomeLoss', 'ifrs-full_ProfitLossFromOperatingActivities', 'ifrs_ProfitLossFromOperatingActivities'),
    ),
    'net_income': (INCOME_STATEMENTS, ('ifrs-full_ProfitLoss', 'ifrs_ProfitLoss')),
    'assets': (('BS',), ('ifrs-full_Assets', 'ifrs_Assets')),
    'liabilities': (('BS',), ('ifrs-full_Liabilities', 'ifrs_Liabilities')),
}


class OpenDartError(RuntimeError):
    """OpenDART status or local error code, without upstream request details."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(f'OpenDART request failed ({code}).')


def _request(endpoint, key, params, *, stream=False):
    if not isinstance(key, str) or not key.strip():
        raise OpenDartError('missing_key')

    try:
        response = requests.get(
            API_URL + endpoint,
            params={'crtfc_key': key.strip(), **params},
            timeout=(5, 15),
            allow_redirects=False,
            stream=stream,
        )
    except requests.RequestException:
        response = None
    if response is None:
        raise OpenDartError('network')
    if not 200 <= response.status_code < 300:
        response.close()
        raise OpenDartError(f'http_{response.status_code}')
    return response


def _get(endpoint, corp_code, key, **params):
    if not isinstance(corp_code, str) or not re.fullmatch('[0-9]{8}', corp_code):
        raise OpenDartError('invalid_corp_code')
    response = _request(endpoint, key, {'corp_code': corp_code, **params})

    try:
        payload = response.json()
    except ValueError:
        payload = None
    status = payload.get('status') if isinstance(payload, dict) else None
    if not isinstance(status, str) or not re.fullmatch('[0-9]{3}', status):
        raise OpenDartError('invalid_response')
    if status not in ('000', '013'):
        raise OpenDartError(status)
    return payload


def _registry_download(key):
    stream = io.BytesIO()
    try:
        with _request('corpCode.xml', key, {}, stream=True) as response:
            for chunk in response.iter_content(chunk_size=65536):
                if stream.tell() + len(chunk) > MAX_REGISTRY_DOWNLOAD:
                    raise OpenDartError('response_too_large')
                stream.write(chunk)
    except requests.RequestException:
        stream = None
    if stream is None:
        raise OpenDartError('network')
    stream.seek(0)
    return stream


def _registry_xml(stream):
    if not zipfile.is_zipfile(stream):
        payload = stream.getvalue()
        match = re.search(rb'<status>([0-9]{3})</status>', payload) if len(payload) <= 65536 else None
        raise OpenDartError(match[1].decode('ascii') if match else 'invalid_response')

    try:
        with zipfile.ZipFile(stream) as archive:
            files = [entry for entry in archive.infolist() if entry.filename.casefold() == 'corpcode.xml']
            if len(files) != 1:
                raise OpenDartError('invalid_response')
            if files[0].file_size > MAX_REGISTRY_XML:
                raise OpenDartError('response_too_large')
            with archive.open(files[0]) as file:
                payload = file.read(MAX_REGISTRY_XML + 1)
    except OpenDartError:
        raise
    except (zipfile.BadZipFile, zlib.error, RuntimeError, OSError):
        raise OpenDartError('invalid_response') from None

    if len(payload) > MAX_REGISTRY_XML:
        raise OpenDartError('response_too_large')
    if b'\x00' in payload or re.search(rb'<!\s*(?:DOCTYPE|ENTITY)\b', payload, re.IGNORECASE):
        raise OpenDartError('invalid_response')
    return io.BytesIO(payload)


def _normalize_name(value):
    name = unicodedata.normalize('NFKC', value).casefold()
    name = name.replace('주식회사', '').replace('(주)', '')
    return ''.join(char for char in name if char.isalnum())


def search_companies(query, key, limit=20):
    """Find listed OpenDART registrants by normalized name or exchange ticker."""
    term = _normalize_name(query) if isinstance(query, str) else ''
    if not term:
        return []
    if not isinstance(limit, int) or not 1 <= limit <= 100:
        raise OpenDartError('invalid_limit')

    candidates = []
    source = _registry_xml(_registry_download(key))
    try:
        elements = ET.iterparse(source, events=('start', 'end'))
        _, root = next(elements)
        if root.tag != 'result':
            raise OpenDartError('invalid_response')
        for event, item in elements:
            if event != 'end' or item.tag != 'list':
                continue
            corp_code = item.findtext('corp_code', '').strip()
            corp_name = item.findtext('corp_name', '').strip()
            stock_code = item.findtext('stock_code', '').strip().upper()
            english = item.findtext('corp_eng_name') or item.findtext('corp_name_eng', '')
            root.remove(item)
            if not corp_name or not re.fullmatch('[0-9]{8}', corp_code) or not re.fullmatch('[A-Z0-9]{6}', stock_code):
                continue
            names = (_normalize_name(corp_name), _normalize_name(english))
            if term == stock_code.casefold():
                rank = 0
            elif term in names:
                rank = 1
            elif any(name.startswith(term) for name in names):
                rank = 2
            elif any(term in name for name in names):
                rank = 3
            else:
                continue
            candidates.append((rank, corp_name, stock_code, corp_code))
    except (ET.ParseError, StopIteration, ValueError):
        raise OpenDartError('invalid_response') from None
    return [
        {'corp_code': corp_code, 'corp_name': corp_name, 'stock_code': stock_code}
        for _, corp_name, stock_code, corp_code in sorted(set(candidates))[:limit]
    ]


def _records(payload):
    if payload['status'] == '013':
        return []
    rows = payload.get('list')
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise OpenDartError('invalid_response')
    return rows


def _compact_date(value):
    if isinstance(value, str) and re.fullmatch('[0-9]{8}', value):
        try:
            return date(int(value[:4]), int(value[4:6]), int(value[6:]))
        except ValueError:
            pass
    return None


def receipt_url(receipt):
    """Return an official DART viewer URL for a well-formed receipt number."""
    if not isinstance(receipt, str) or not re.fullmatch('[0-9]{14}', receipt) or not _compact_date(receipt[:8]):
        return None
    return RECEIPT_URL + receipt


def fetch_company(corp_code, key):
    """Return the official company profile fields and OpenDART guide URL."""
    payload = _get('company.json', corp_code, key)
    if payload['status'] == '013':
        raise OpenDartError('013')
    if not isinstance(payload.get('corp_name'), str) or not payload['corp_name'].strip():
        raise OpenDartError('invalid_response')
    return {
        **{field: payload[field].strip() for field in PROFILE_FIELDS if isinstance(payload.get(field), str)},
        'corp_code': corp_code,
        'source_url': PROFILE_GUIDE,
    }


def fetch_filings(corp_code, key):
    """Return up to 20 recent disclosures with validated DART viewer URLs."""
    payload = _get('list.json', corp_code, key, page_no=1, page_count=20, sort='date', sort_mth='desc')
    filings = []
    seen = set()
    for record in _records(payload):
        if record.get('corp_code', corp_code) != corp_code:
            continue
        receipt = record.get('rcept_no')
        source = receipt_url(receipt)
        title = record.get('report_nm')
        received = record.get('rcept_dt')
        if not source or receipt in seen or not _compact_date(received) or not isinstance(title, str) or not title.strip():
            continue
        filings.append({
            'rcept_no': receipt,
            'report_nm': title.strip(),
            'rcept_dt': received,
            'corp_name': record.get('corp_name', ''),
            'source_url': source,
        })
        seen.add(receipt)
    return filings


def _amount(raw):
    if not isinstance(raw, str):
        return None
    value = raw.strip()
    if value.startswith('(') and value.endswith(')'):
        value = '-' + value[1:-1]
    if not re.fullmatch(r'[+-]?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?', value):
        return None
    number = Decimal(value.replace(',', ''))
    return int(number) if number == number.to_integral_value() else number


def _metric(records, statements, account_ids):
    candidates = []
    for row in records:
        statement = row.get('sj_div')
        account = row.get('account_id')
        if statement not in statements or account not in account_ids:
            continue
        receipt = row.get('rcept_no')
        source = receipt_url(receipt)
        currency = row.get('currency')
        value = _amount(row.get('thstrm_amount'))
        if not source or not isinstance(currency, str) or not re.fullmatch('[A-Z]{3}', currency) or value is None:
            continue
        rank = (statements.index(statement), account_ids.index(account))
        candidates.append((rank, {
            'value': value, 'currency': currency, 'statement': statement,
            'account_id': account, 'account_name': row.get('account_nm', ''),
            'rcept_no': receipt, 'source_url': source,
        }))

    if not candidates:
        return None
    best = min(rank for rank, _ in candidates)
    matches = [metric for rank, metric in candidates if rank == best]
    if any(metric != matches[0] for metric in matches[1:]):
        return None
    return matches[0]


def fetch_annual(corp_code, year, key):
    """Return annual consolidated (CFS) metrics in unscaled reported currency units.

    Missing, ambiguous or nonstandard accounts are omitted. Statement codes IS,
    CIS and BS and each metric's account code/name remain attached to its amount.
    """
    fiscal_year = str(year)
    if not re.fullmatch('[0-9]{4}', fiscal_year) or int(fiscal_year) < 2015:
        raise OpenDartError('invalid_year')
    payload = _get('fnlttSinglAcntAll.json', corp_code, key, bsns_year=fiscal_year, reprt_code='11011', fs_div='CFS')
    rows = [
        row for row in _records(payload)
        if row.get('corp_code', corp_code) == corp_code
        and row.get('bsns_year', fiscal_year) == fiscal_year
        and row.get('reprt_code', '11011') == '11011'
        and row.get('fs_div', 'CFS') == 'CFS'
    ]
    metrics = {
        name: metric
        for name, (statements, accounts) in ANNUAL_ACCOUNTS.items()
        if (metric := _metric(rows, statements, accounts)) is not None
    }
    return {'corp_code': corp_code, 'fiscal_year': int(fiscal_year), 'scope': 'CFS', 'metrics': metrics}
