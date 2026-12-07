"""Live issuer metadata and recent filings from SEC EDGAR Submissions."""

from datetime import date, datetime, timezone
import os
import re

import requests

from nora_data import COMPANY_REGISTRY, DEFAULT_NORA_USER_AGENT
from revenue_filing_tool import SEC_SUBMISSIONS_URL, SecClient, make_sec_source_url


ACCESSION = re.compile(r"[0-9]{10}-[0-9]{2}-[0-9]{6}")
ARCHIVE_DOCUMENT = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*(?:/[A-Za-z0-9_-][A-Za-z0-9_.-]*)*")


class SecCompanySourceError(RuntimeError):
    """A diagnostic with a stable kind and no raw network or response details."""

    def __init__(self, kind, message, *, status=None, retry_after_seconds=None):
        super().__init__(message)
        self.kind = kind
        self.status = status
        self.retry_after_seconds = retry_after_seconds


def _request_error(exc):
    if isinstance(exc, requests.exceptions.ProxyError):
        return SecCompanySourceError("proxy", "The deployment proxy could not connect to SEC EDGAR.")
    if isinstance(exc, requests.Timeout):
        return SecCompanySourceError("timeout", "The SEC EDGAR request timed out.")
    response = exc.response
    if response is None:
        return SecCompanySourceError("connection", "SEC EDGAR could not be reached.")
    status = response.status_code
    if status == 429:
        retry_after = response.headers.get("Retry-After", "").strip()
        seconds = int(retry_after) if re.fullmatch(r"[0-9]{1,9}", retry_after) else None
        return SecCompanySourceError("rate_limited", "SEC EDGAR returned HTTP 429.", status=status,
                                     retry_after_seconds=seconds)
    if status == 403:
        return SecCompanySourceError("forbidden", "SEC EDGAR returned HTTP 403.", status=status)
    return SecCompanySourceError("http_error", f"SEC EDGAR returned HTTP {status}.", status=status)


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def _iso_date(value):
    text = _text(value)
    # Former names can include ISO timestamps. Filing dates use calendar dates.
    day = text.split("T", 1)[0]
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
        try:
            return date.fromisoformat(day).isoformat()
        except ValueError:
            pass
    return ""


def _profile(payload, ticker, cik):
    companies = payload.get("formerNames")
    former_names = [
        {"name": _text(item["name"]), "from_date": _iso_date(item.get("from")),
         "to_date": _iso_date(item.get("to"))}
        for item in companies if isinstance(item, dict) and _text(item.get("name"))
    ] if isinstance(companies, list) else []
    profile = {
        "ticker": ticker,
        "cik": cik,
        "former_names": former_names,
    }
    for field in ("tickers", "exchanges"):
        values = payload.get(field)
        profile[field] = [value.strip() for value in values if _text(value)] if isinstance(values, list) else []
    fields = {
        "name": "name", "entity_type": "entityType", "sic": "sic", "sic_description": "sicDescription",
        "fiscal_year_end": "fiscalYearEnd", "incorporation": "stateOfIncorporationDescription",
    }
    profile.update({key: _text(payload.get(field)) for key, field in fields.items()})
    return profile


def _recent_filings(recent, cik, limit, forms):
    columns = {
        key: recent[key] if isinstance(recent.get(key), list) else []
        for key in ("form", "filingDate", "reportDate", "accessionNumber", "primaryDocument")
    }
    selected_forms = set(forms) if forms is not None else None
    rows = []
    seen = set()
    for index, form_value in enumerate(columns["form"]):
        form = _text(form_value)
        if not form or (selected_forms is not None and form not in selected_forms):
            continue
        fields = {key: values[index] if index < len(values) else "" for key, values in columns.items()}
        accession = _text(fields["accessionNumber"])
        filed = _iso_date(fields["filingDate"])
        if not ACCESSION.fullmatch(accession) or not filed or accession in seen:
            continue
        seen.add(accession)
        document = _text(fields["primaryDocument"])
        rows.append({
            "form": form,
            "filing_date": filed,
            "report_date": _iso_date(fields["reportDate"]),
            "accession": accession,
            "source_url": make_sec_source_url(cik, accession, f"{accession}-index.htm"),
            "document_url": make_sec_source_url(cik, accession, document) if ARCHIVE_DOCUMENT.fullmatch(document) else "",
        })
    return sorted(rows, key=lambda row: row["filing_date"], reverse=True)[:limit]


def fetch_company_information(ticker, user_agent=None, *, limit=10, forms=None):
    """Fetch one registered issuer, limiting the feed's recent filing records.

    Sources come from the live SEC submissions JSON. The archive links use
    the confirmed issuer CIK and the accession number from that response.
    """
    ticker = _text(ticker).upper()
    if ticker not in COMPANY_REGISTRY:
        raise ValueError("Select a supported company ticker.")
    if not isinstance(limit, int) or limit < 1:
        raise ValueError("Filing limit must be a positive integer.")
    if isinstance(forms, str):
        forms = (forms,)
    cik = COMPANY_REGISTRY[ticker]["cik"]
    source_url = SEC_SUBMISSIONS_URL.format(cik=cik)
    client = SecClient(user_agent=user_agent or os.getenv("SEC_USER_AGENT") or DEFAULT_NORA_USER_AGENT, timeout=12)
    try:
        with client.session:
            payload = client.get_json(source_url)
    except ValueError:
        raise SecCompanySourceError("invalid_response", "SEC EDGAR returned invalid submissions data.") from None
    except requests.RequestException as exc:
        raise _request_error(exc) from None

    if (not isinstance(payload, dict) or str(payload.get("cik")).zfill(10) != cik
            or not _text(payload.get("name"))):
        raise SecCompanySourceError("invalid_response", "SEC EDGAR returned invalid issuer metadata.")
    filings = payload.get("filings")
    recent = filings.get("recent") if isinstance(filings, dict) else None
    if not isinstance(recent, dict) or not isinstance(recent.get("form"), list):
        raise SecCompanySourceError("invalid_response", "SEC EDGAR returned invalid recent filing metadata.")
    return {
        "profile": _profile(payload, ticker, cik),
        "filings": _recent_filings(recent, cik, limit, forms),
        "source_url": source_url,
        "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
