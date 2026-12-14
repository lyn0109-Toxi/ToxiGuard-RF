from __future__ import annotations

import io
import html
import json
import math
import sys
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from rf_i18n import tr, bi, formatter


APP_DIR = Path(__file__).resolve().parent
WORKSPACE_ROOT = APP_DIR.parent
for import_path in (APP_DIR, WORKSPACE_ROOT):
    if str(import_path) not in sys.path:
        sys.path.insert(0, str(import_path))

SCENARIOS: dict[str, dict[str, Any]] = {
    "Custom project": {
        "company": "Example Pharma",
        "product": "TG-001",
        "indication": "Target indication",
        "reported_sales": 1200.0,
        "anchor_year": 2025,
        "current_share": 18.0,
        "market_cagr": 7.5,
        "initial_share": 0.8,
        "peak_share": 16.0,
        "uptake_speed": 0.55,
        "payer_access": 78.0,
        "competition_drag": 4.0,
        "patients": 420000,
        "patient_growth": 2.5,
        "diagnosis_rate": 72.0,
        "treatment_rate": 64.0,
        "eligible_rate": 42.0,
        "annual_price": 28500.0,
        "adherence": 76.0,
        "market_weight": 60.0,
    },
    "Immunology follow-on entrant": {
        "company": "Example Pharma",
        "product": "TG-Inflam",
        "indication": "Moderate-to-severe immune disease",
        "reported_sales": 2600.0,
        "anchor_year": 2025,
        "current_share": 22.0,
        "market_cagr": 6.2,
        "initial_share": 1.2,
        "peak_share": 13.0,
        "uptake_speed": 0.48,
        "payer_access": 72.0,
        "competition_drag": 6.0,
        "patients": 680000,
        "patient_growth": 1.8,
        "diagnosis_rate": 78.0,
        "treatment_rate": 58.0,
        "eligible_rate": 36.0,
        "annual_price": 34000.0,
        "adherence": 72.0,
        "market_weight": 65.0,
    },
    "Oncology label-expansion asset": {
        "company": "Example Pharma",
        "product": "TG-Onco",
        "indication": "Second-line solid tumor segment",
        "reported_sales": 4100.0,
        "anchor_year": 2025,
        "current_share": 28.0,
        "market_cagr": 9.8,
        "initial_share": 0.7,
        "peak_share": 18.0,
        "uptake_speed": 0.68,
        "payer_access": 86.0,
        "competition_drag": 5.0,
        "patients": 124000,
        "patient_growth": 3.1,
        "diagnosis_rate": 82.0,
        "treatment_rate": 70.0,
        "eligible_rate": 44.0,
        "annual_price": 112000.0,
        "adherence": 62.0,
        "market_weight": 55.0,
    },
    "Rare disease premium therapy": {
        "company": "Example Pharma",
        "product": "TG-Rare",
        "indication": "Genetically defined rare disease",
        "reported_sales": 420.0,
        "anchor_year": 2025,
        "current_share": 12.0,
        "market_cagr": 11.5,
        "initial_share": 2.2,
        "peak_share": 24.0,
        "uptake_speed": 0.82,
        "payer_access": 69.0,
        "competition_drag": 2.0,
        "patients": 18500,
        "patient_growth": 2.1,
        "diagnosis_rate": 54.0,
        "treatment_rate": 48.0,
        "eligible_rate": 62.0,
        "annual_price": 285000.0,
        "adherence": 81.0,
        "market_weight": 45.0,
    },
    "Metabolic chronic-use asset": {
        "company": "Example Pharma",
        "product": "TG-Metabo",
        "indication": "Large chronic metabolic disease",
        "reported_sales": 5200.0,
        "anchor_year": 2025,
        "current_share": 31.0,
        "market_cagr": 13.5,
        "initial_share": 1.6,
        "peak_share": 21.0,
        "uptake_speed": 0.72,
        "payer_access": 64.0,
        "competition_drag": 7.0,
        "patients": 7200000,
        "patient_growth": 3.4,
        "diagnosis_rate": 62.0,
        "treatment_rate": 44.0,
        "eligible_rate": 18.0,
        "annual_price": 9800.0,
        "adherence": 68.0,
        "market_weight": 70.0,
    },
}


VERIFIED_REVENUE_ANCHORS: dict[str, dict[str, Any]] = {
    "MRK": {
        "ticker": "MRK",
        "name": "Merck & Co., Inc.",
        "value_millions": 65011.0,
        "fiscal_year": 2025,
        "filed": "2026-02-03",
        "concept": "Total Sales",
        "unit": "USD millions",
        "source_type": "Company Annual Report",
        "source_url": "https://www.merck.com/news/merck-highlights-progress-advancing-broad-diverse-pipeline/",
        "accession": "official-fy2025-results",
        "note": "Built-in official anchor from the existing Revenue Forecast workspace. Confirm the original filing or annual report table before external use.",
    },
    "LLY": {
        "ticker": "LLY",
        "name": "Eli Lilly and Company",
        "value_millions": 65179.0,
        "fiscal_year": 2025,
        "filed": "2026-02-12",
        "concept": "Revenue",
        "unit": "USD millions",
        "source_type": "Company Annual Report",
        "source_url": "https://www.lilly.com/about/key-facts",
        "accession": "official-fy2025-key-facts",
        "note": "Company-level revenue is not product-level or indication-level market size.",
    },
    "PFE": {
        "ticker": "PFE",
        "name": "Pfizer Inc.",
        "value_millions": 62579.0,
        "fiscal_year": 2025,
        "filed": "2026",
        "concept": "Revenues",
        "unit": "USD millions",
        "source_type": "Company Annual Report",
        "source_url": "https://annualreview.pfizer.com/",
        "accession": "official-fy2025-annual-review",
        "note": "Use the official annual review or SEC filing table for final footnote review.",
    },
    "JNJ": {
        "ticker": "JNJ",
        "name": "Johnson & Johnson",
        "value_millions": 94200.0,
        "fiscal_year": 2025,
        "filed": "2026-01-21",
        "concept": "Full-Year reported sales",
        "unit": "USD millions",
        "source_type": "Company Annual Report",
        "source_url": "https://www.investor.jnj.com/investor-news/news-details/2026/Johnson--Johnson-reports-Q4-and-Full-Year-2025-results/default.aspx",
        "accession": "official-fy2025-results",
        "note": "Confirm segment/product split before using as an indication market anchor.",
    },
    "ABBV": {
        "ticker": "ABBV",
        "name": "AbbVie Inc.",
        "value_millions": 61200.0,
        "fiscal_year": 2025,
        "filed": "2026-02-20",
        "concept": "Worldwide net revenues",
        "unit": "USD millions",
        "source_type": "SEC EDGAR 10-K / 20-F",
        "source_url": "https://www.sec.gov/Archives/edgar/data/1551152/000155115226000008/abbv-20251231.htm",
        "accession": "0001551152-26-000008",
        "note": "Entered at one-decimal-billion precision from the existing workspace anchor.",
    },
    "GSK": {
        "ticker": "GSK",
        "name": "GSK plc",
        "value_millions": 32667.0,
        "fiscal_year": 2025,
        "filed": "2026-02-04",
        "concept": "Group turnover",
        "unit": "GBP millions",
        "source_type": "Company Annual Report",
        "source_url": "https://www.gsk.com/en-gb/investors/financial-reports/annual-report-2025/",
        "accession": "official-fy2025-annual-report",
        "note": "Values are GBP. Keep model inputs in one currency unless an explicit FX conversion is documented.",
    },
}


COMPANY_ALIASES = {
    "ABBVIE": "ABBV",
    "BMS": "BMY",
    "BRISTOL MYERS SQUIBB": "BMY",
    "BRISTOL-MYERS SQUIBB": "BMY",
    "ELI LILLY": "LLY",
    "LILLY": "LLY",
    "MERCK": "MRK",
    "MERCK & CO": "MRK",
    "PFIZER": "PFE",
    "JOHNSON & JOHNSON": "JNJ",
    "JOHNSON JOHNSON": "JNJ",
    "GLAXOSMITHKLINE": "GSK",
    "GSK PLC": "GSK",
}


PHASE_POS = {
    "Preclinical": 3.0,
    "Phase 1": 7.9,
    "Phase 2": 15.0,
    "Phase 3": 50.0,
    "Filing / Review": 90.0,
    "Approved": 100.0,
}


@dataclass
class ForecastInput:
    company: str
    product: str
    indication: str
    reported_sales: float
    anchor_year: int
    current_share: float
    market_cagr: float
    initial_share: float
    peak_share: float
    uptake_speed: float
    payer_access: float
    competition_drag: float
    patients: float
    patient_growth: float
    diagnosis_rate: float
    treatment_rate: float
    eligible_rate: float
    annual_price: float
    adherence: float
    market_weight: float
    source_type: str
    evidence_url: str
    filing_date: str
    accession: str
    reviewer_note: str
    currency_label: str
    revenue_scope: str = "Illustrative assumption"


@dataclass
class PipelineInput:
    asset: str
    indication: str
    phase: str
    launch_year: int
    probability: float
    label_factor: float
    economics: float
    nct: str
    source_type: str
    evidence_url: str
    note: str


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def fmt_money(value: float, currency: str = "USD") -> str:
    if not math.isfinite(value):
        return "-"
    prefix = "$" if currency.upper() == "USD" else f"{currency} "
    return f"{prefix}{value:,.0f}M"


def fmt_pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def normalise_company_query(query: str) -> str:
    return " ".join("".join(ch if ch.isalnum() or ch in {"&", " "} else " " for ch in query.upper()).split())


def resolve_builtin_anchor(query: str, year: int | None = None) -> dict[str, Any] | None:
    cleaned = normalise_company_query(query)
    ticker = COMPANY_ALIASES.get(cleaned, cleaned)
    anchor = VERIFIED_REVENUE_ANCHORS.get(ticker)
    if anchor and year is not None and anchor["fiscal_year"] != year:
        return None
    return anchor


@st.cache_data(show_spinner=False, ttl=60 * 60)
def sec_lookup_cached(query: str, year: int | None, product: str | None) -> dict[str, Any]:
    """Return one annual company total for the explicitly requested fiscal year."""
    from nora_data import fetch_company_revenue, search_companies

    if year is None:
        raise ValueError("Choose a fiscal year before looking up company revenue.")
    candidates = search_companies(query)
    if len(candidates) != 1:
        raise ValueError("Use one supported company name or its exact ticker.")
    rows = fetch_company_revenue(candidates[0]["ticker"])
    matches = [row for row in rows if row["fiscal_year"] == int(year)]
    if len(matches) != 1:
        raise ValueError(f"No unambiguous annual company revenue is available for FY {year}.")
    row = matches[0]
    return {
        "ticker": row["ticker"],
        "name": row["company"],
        "value_millions": float(row["revenue"]) / 1_000_000,
        "fiscal_year": row["fiscal_year"],
        "filed": row["filed"],
        "concept": row["concept"],
        "unit": f"{row['currency']} millions",
        "source_type": "SEC EDGAR 10-K / 20-F",
        "source_url": row["source_url"],
        "accession": row["accession"],
        "period_start": row["period_start"],
        "period_end": row["period_end"],
        "note": (
            f"SEC annual company revenue, {row['period_start']}–{row['period_end']}. "
            "Company totals cannot be used as a product or indication market anchor."
        ),
    }


def calculate_forecast(input_data: ForecastInput, launch_year: int | None = None) -> pd.DataFrame:
    if input_data.revenue_scope == "Company total":
        raise ValueError("Company total revenue cannot be divided by product market share. Supply a matching product/indication anchor.")
    if input_data.current_share <= 0 or input_data.market_cagr < -100 or input_data.patient_growth < -100:
        raise ValueError("Share must be positive and growth cannot be below -100%.")
    launch_year = launch_year if launch_year is not None else input_data.anchor_year + 1
    current_share = clamp(input_data.current_share / 100, 0.001, 1)
    market_cagr = input_data.market_cagr / 100
    initial_share = clamp(input_data.initial_share / 100, 0, 1)
    peak_share = clamp(input_data.peak_share / 100, 0, 1)
    uptake_speed = clamp(input_data.uptake_speed, 0.05, 2)
    payer_access = clamp(input_data.payer_access / 100, 0, 1)
    competition_drag = clamp(input_data.competition_drag / 100, 0, 1)
    patient_growth = input_data.patient_growth / 100
    diagnosis_rate = clamp(input_data.diagnosis_rate / 100, 0, 1)
    treatment_rate = clamp(input_data.treatment_rate / 100, 0, 1)
    eligible_rate = clamp(input_data.eligible_rate / 100, 0, 1)
    adherence = clamp(input_data.adherence / 100, 0, 1)
    market_weight = clamp(input_data.market_weight / 100, 0, 1)

    base_tam = input_data.reported_sales / current_share
    rows: list[dict[str, float | int]] = []
    for index in range(8):
        forecast_year = index + 1
        year = input_data.anchor_year + forecast_year
        market_tam = base_tam * (1 + market_cagr) ** forecast_year
        commercial_year = max(0, year - launch_year + 1)
        ramp = 1 - math.exp(-uptake_speed * max(0, commercial_year - 1))
        target_share = initial_share + (peak_share - initial_share) * ramp
        erosion = max(0, 1 - competition_drag * max(0, commercial_year - 1))
        adjusted_share = clamp(target_share * erosion, 0, 1) if commercial_year else 0.0
        market_model = market_tam * adjusted_share * payer_access

        patient_pool = input_data.patients * (1 + patient_growth) ** forecast_year
        addressable_patients = patient_pool * diagnosis_rate * treatment_rate * eligible_rate
        treated_patients = addressable_patients * adjusted_share * adherence * payer_access
        patient_model = treated_patients * input_data.annual_price / 1_000_000
        triangulated = market_model * market_weight + patient_model * (1 - market_weight)

        rows.append(
            {
                "Year": year,
                "Forecast Year": forecast_year,
                "Commercial Year": commercial_year,
                "Base TAM": base_tam,
                "Market TAM": market_tam,
                "Adjusted Share": adjusted_share,
                "Market Model": market_model,
                "Patient Pool": patient_pool,
                "Addressable Patients": addressable_patients,
                "Treated Patients": treated_patients,
                "Patient Model": patient_model,
                "Triangulated Forecast": triangulated,
            }
        )
    return pd.DataFrame(rows)


def calculate_pipeline(input_data: ForecastInput, pipeline: PipelineInput, forecast: pd.DataFrame) -> pd.DataFrame:
    risk_factor = (
        clamp(pipeline.probability / 100, 0, 1)
        * clamp(pipeline.label_factor / 100, 0, 1)
        * clamp(pipeline.economics / 100, 0, 1)
    )
    forecast = calculate_forecast(input_data, pipeline.launch_year)
    rows = []
    for _, row in forecast.iterrows():
        commercial_year = int(row["Year"]) - pipeline.launch_year + 1
        unadjusted = float(row["Triangulated Forecast"]) if commercial_year >= 1 else 0.0
        rows.append(
            {
                "Year": int(row["Year"]),
                "Commercial Year": max(0, commercial_year),
                "Unadjusted Revenue": unadjusted,
                "Risk Factor": risk_factor,
                "Risk-Adjusted Revenue": unadjusted * risk_factor,
            }
        )
    return pd.DataFrame(rows)


def calculate_confidence(input_data: ForecastInput, lookup_matched: bool) -> tuple[int, str]:
    fields = [bool(input_data.source_type), bool(input_data.evidence_url),
              bool(input_data.accession and input_data.accession != "manual-review-needed"),
              bool(input_data.filing_date), bool(input_data.reviewer_note.strip())]
    return round(100 * sum(fields) / len(fields)), "Metadata completeness only; source values remain unverified. Not a probability or accuracy score."


def validation_checks(
    input_data: ForecastInput,
    pipeline: PipelineInput,
    forecast: pd.DataFrame,
    pipeline_forecast: pd.DataFrame,
    confidence: int,
) -> pd.DataFrame:
    current_share = clamp(input_data.current_share / 100, 0.001, 1)
    base_tam = input_data.reported_sales / current_share
    risk_factor = (
        clamp(pipeline.probability / 100, 0, 1)
        * clamp(pipeline.label_factor / 100, 0, 1)
        * clamp(pipeline.economics / 100, 0, 1)
    )

    checks = [
        (
            "Evidence",
            "Primary revenue source",
            "Review",
            input_data.source_type,
            "Use SEC 10-K/20-F, annual report, or DART as the final primary source.",
        ),
        (
            "Evidence",
            "Evidence URL",
            "Review" if input_data.evidence_url.startswith("https://") else "Fix",
            input_data.evidence_url or "missing",
            "Keep the source URL in the final memo.",
        ),
        (
            "Evidence",
            "Accession / report ID",
            "Review",
            input_data.accession or "missing",
            "Add SEC accession, annual report ID, or official report reference.",
        ),
        (
            "Calculation",
            "Base TAM",
            "Pass" if math.isfinite(base_tam) and base_tam > 0 else "Fix",
            f"{fmt_money(input_data.reported_sales, input_data.currency_label)} / {input_data.current_share:.1f}% = {fmt_money(base_tam, input_data.currency_label)}",
            "Confirm that company-level sales are appropriate for this product/indication market.",
        ),
        (
            "Calculation",
            "Year sequence",
            "Pass" if forecast["Year"].is_monotonic_increasing else "Fix",
            f"FY {forecast['Year'].min()}-{forecast['Year'].max()}",
            "Forecast years should be continuous.",
        ),
        (
            "Calculation",
            "Patient model",
            "Pass" if input_data.patients > 0 and input_data.annual_price > 0 else "Fix",
            f"{input_data.patients:,.0f} patients x net annual price {input_data.annual_price:,.0f}",
            "Confirm epidemiology, treated population, eligibility, and price.",
        ),
        (
            "Pipeline",
            "Risk factor",
            "Pass" if risk_factor > 0 else "Fix",
            f"{pipeline.probability:.1f}% x {pipeline.label_factor:.1f}% x {pipeline.economics:.1f}% = {fmt_pct(risk_factor)}",
            "PoS, label factor, and economics should have traceable assumptions.",
        ),
        (
            "Pipeline",
            "Launch window",
            "Pass" if pipeline.launch_year in set(forecast["Year"].astype(int)) else "Review",
            f"Launch FY {pipeline.launch_year}",
            "If launch is outside the model horizon, extend forecast or revise timing.",
        ),
        (
            "Overall",
            "Metadata completeness",
            "Review",
            f"{confidence}%",
            "Strengthen source ID, URL, memo, and official lookup before external use.",
        ),
    ]
    return pd.DataFrame(checks, columns=["Group", "Check", "Status", "Basis", "Next action"])


def markdown_memo(
    input_data: ForecastInput,
    pipeline: PipelineInput,
    forecast: pd.DataFrame,
    pipeline_forecast: pd.DataFrame,
    confidence: int,
    checks: pd.DataFrame,
) -> str:
    peak = forecast.loc[forecast["Triangulated Forecast"].idxmax()]
    year5 = forecast.iloc[min(4, len(forecast) - 1)]
    base_tam = forecast.iloc[0]["Base TAM"]
    pipeline_peak = pipeline_forecast.loc[pipeline_forecast["Risk-Adjusted Revenue"].idxmax()]
    open_items = checks[checks["Status"] != "Pass"]

    lines = [
        "# Revenue Forecast Evidence Memo",
        "",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"Company: {input_data.company}",
        f"Product / asset: {input_data.product}",
        f"Indication market: {input_data.indication}",
        "",
        "## Official Sales Anchor",
        "",
        f"- Source type: {input_data.source_type}",
        f"- Source URL: {input_data.evidence_url or 'review needed'}",
        f"- Filing / report date: {input_data.filing_date or 'review needed'}",
        f"- Accession / report ID: {input_data.accession or 'review needed'}",
        f"- Reported sales anchor: {fmt_money(input_data.reported_sales, input_data.currency_label)}",
        f"- Current share assumption: {input_data.current_share:.1f}%",
        f"- Implied base TAM: {fmt_money(base_tam, input_data.currency_label)}",
        f"- Metadata completeness: {confidence}% (not evidence validity)",
        "- Source verification: UNVERIFIED; analyst review required.",
        f"- Revenue scope: {input_data.revenue_scope}",
        "",
        "## Forecast Result",
        "",
        f"- Year 5 forecast: {fmt_money(float(year5['Triangulated Forecast']), input_data.currency_label)} in FY {int(year5['Year'])}",
        f"- Peak sales: {fmt_money(float(peak['Triangulated Forecast']), input_data.currency_label)} in FY {int(peak['Year'])}",
        f"- Market CAGR: {input_data.market_cagr:.1f}%",
        f"- Peak share assumption: {input_data.peak_share:.1f}%",
        f"- Payer access: {input_data.payer_access:.1f}%",
        f"- Competition drag: {input_data.competition_drag:.1f}% per year",
        "",
        "## Patient-Based Cross-Check",
        "",
        f"- Patients: {input_data.patients:,.0f}",
        f"- Diagnosis / treatment / eligible: {input_data.diagnosis_rate:.1f}% / {input_data.treatment_rate:.1f}% / {input_data.eligible_rate:.1f}%",
        f"- Net annual price: {input_data.annual_price:,.0f}",
        f"- Adherence / persistence: {input_data.adherence:.1f}%",
        f"- Peak patient model: {fmt_money(float(forecast['Patient Model'].max()), input_data.currency_label)}",
        "",
        "## Pipeline Risk Adjustment",
        "",
        f"- Asset: {pipeline.asset}",
        f"- Phase: {pipeline.phase}",
        f"- Expected launch year: FY {pipeline.launch_year}",
        f"- Risk factor: {pipeline.probability:.1f}% x {pipeline.label_factor:.1f}% x {pipeline.economics:.1f}%",
        f"- Risk-adjusted peak: {fmt_money(float(pipeline_peak['Risk-Adjusted Revenue']), input_data.currency_label)} in FY {int(pipeline_peak['Year'])}",
        f"- Clinical evidence: {pipeline.source_type}; {pipeline.evidence_url}",
        "",
        "## Open Review Items",
        "",
    ]
    if open_items.empty:
        lines.append("- No major open item from the current automated checks. Confirm source table units and footnotes before external use.")
    else:
        for _, row in open_items.iterrows():
            lines.append(f"- {row['Check']}: {row['Status']} - {row['Next action']}")
    lines.extend(
        [
            "",
            "## Reviewer Note",
            "",
            input_data.reviewer_note.strip() or "Review official source table, unit, footnotes, product/indication scope, and sensitivity assumptions before final use.",
        ]
    )
    return "\n".join(lines)


def build_csv_bytes(forecast: pd.DataFrame, pipeline_forecast: pd.DataFrame) -> bytes:
    merged = forecast.merge(pipeline_forecast, on="Year", how="left")
    return merged.to_csv(index=False).encode("utf-8-sig")


def apply_anchor_to_session(anchor: dict[str, Any]) -> None:
    currency = anchor.get("unit", "USD").split()[0].upper()
    if currency not in {"USD", "GBP", "EUR", "JPY", "KRW", "DKK"}:
        raise ValueError(f"Unsupported forecast currency: {currency}.")
    st.session_state["revenue_scope"] = "Company total"
    st.session_state["company"] = anchor["name"]
    st.session_state["reported_sales"] = float(anchor["value_millions"])
    st.session_state["anchor_year"] = int(anchor["fiscal_year"])
    st.session_state["source_type"] = anchor["source_type"]
    st.session_state["evidence_url"] = anchor["source_url"]
    st.session_state["filing_date"] = anchor["filed"]
    st.session_state["accession"] = anchor["accession"]
    st.session_state["currency_label"] = currency


def scenario_session_defaults(defaults: dict[str, Any]) -> dict[str, Any]:
    return {
        **defaults,
        "revenue_scope": "Illustrative assumption",
        "currency_label": "USD",
        "source_type": "Manual review needed",
        "evidence_url": "",
        "filing_date": "",
        "accession": "manual-review-needed",
        "reviewer_note": "Illustrative scenario. Supply matching product or indication evidence before external use.",
        "pipeline_asset": defaults["product"],
        "pipeline_indication": defaults["indication"],
        "pipeline_phase": "Phase 2",
        "pipeline_launch_year": int(defaults["anchor_year"]) + 3,
        "pipeline_probability": PHASE_POS["Phase 2"],
        "pipeline_label_factor": 65.0,
        "pipeline_economics": 100.0,
        "pipeline_nct": "",
        "pipeline_source_type": "ClinicalTrials.gov / company IR",
        "pipeline_evidence_url": "",
        "pipeline_note": "",
    }


def ensure_session_defaults(defaults: dict[str, Any]) -> None:
    for key, value in scenario_session_defaults(defaults).items():
        st.session_state.setdefault(key, value)


def load_scenario(scenario: str) -> None:
    """Reset the scenario and its provenance only after an explicit load action."""
    for key, value in scenario_session_defaults(SCENARIOS[scenario]).items():
        st.session_state[key] = value
    for key in ("latest_anchor", "pending_anchor", "lookup_query", "lookup_year", "lookup_product", "rf_lookup_notice"):
        st.session_state.pop(key, None)
    st.session_state["lookup_matched"] = False


def render_header() -> None:
    st.markdown(
        """
        <style>
        .stApp { background: #f5f8fa; }
        section[data-testid="stSidebar"] { background: #ffffff; border-right: 1px solid #d9e3df; }
        .tg-hero {
          border: 1px solid #d9e3df;
          border-radius: 8px;
          padding: 24px 26px;
          background: linear-gradient(135deg, #ffffff 0%, #eef7f6 58%, #edf4fa 100%);
          box-shadow: 0 14px 34px rgba(31, 45, 41, 0.06);
          margin-bottom: 18px;
        }
        .tg-hero small {
          display: block; color: #0f766e; font-weight: 800; letter-spacing: .04em;
          text-transform: uppercase; margin-bottom: 6px;
        }
        .tg-hero h1 { color: #102f43; margin: 0 0 6px; font-size: 2.25rem; }
        .tg-hero p { color: #536776; margin: 0; max-width: 920px; }
        .block-note {
          border-left: 4px solid #0f766e; background: #ffffff; padding: 12px 14px;
          border-radius: 6px; color: #354852; margin: 10px 0 16px;
        }
        </style>
        <div class="tg-hero">
          <small>Business Evidence Module · RF 1.1.0</small>
          <h1>ToxiGuard Revenue Forecast Intelligence</h1>
          <p>공식 매출 anchor를 기준으로 시장 점유율, 환자 수, 순가격, payer access, 경쟁 강도, 임상 risk를 연결해 partner-ready revenue evidence memo를 만듭니다.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def sidebar_inputs() -> tuple[ForecastInput, PipelineInput, bool]:
    scenario = st.sidebar.selectbox(tr("Scenario template"), list(SCENARIOS.keys()), format_func=formatter(), key="rf_scenario_template")
    defaults = SCENARIOS[scenario]
    pending_anchor = st.session_state.pop("pending_anchor", None)
    if pending_anchor:
        apply_anchor_to_session(pending_anchor)
    ensure_session_defaults(defaults)
    if st.sidebar.button(tr("Load scenario"), width="stretch"):
        load_scenario(scenario)

    with st.sidebar.expander(bi('01 · Revenue anchor', '01 · 매출 근거'), expanded=True):
        st.selectbox(tr("Revenue scope / 매출 범위"), ["Illustrative assumption", "Company total", "Product / indication matched"], key="revenue_scope", format_func=formatter())
        company = st.text_input(tr("Company"), key="company")
        product = st.text_input(tr("Product / asset"), key="product")
        indication = st.text_input(tr("Indication market"), key="indication")
        currency_label = st.selectbox(tr("Currency label"), ["USD", "GBP", "EUR", "JPY", "KRW", "DKK"], key="currency_label", format_func=formatter())
        reported_sales = st.number_input(
            tr("Revenue input, million"),
            min_value=0.0,
            step=10.0,
            key="reported_sales",
        )
        anchor_year = st.number_input(
            tr("Anchor year"),
            min_value=2000,
            max_value=2100,
            step=1,
            key="anchor_year",
        )
        current_share = st.number_input(
            tr("Current product share, %"),
            min_value=0.1,
            max_value=100.0,
            step=0.1,
            key="current_share",
        )

    with st.sidebar.expander(bi('02 · Market assumptions', '02 · 시장 가정'), expanded=False):
        market_cagr = st.number_input(tr("Market CAGR, %"), step=0.1, key="market_cagr")
        initial_share = st.number_input(tr("Initial share, %"), min_value=0.0, max_value=100.0, step=0.1, key="initial_share")
        peak_share = st.number_input(tr("Peak share, %"), min_value=0.0, max_value=100.0, step=0.1, key="peak_share")
        uptake_speed = st.slider(tr("Uptake speed"), min_value=0.15, max_value=1.25, step=0.05, key="uptake_speed")
        payer_access = st.number_input(tr("Payer access, %"), min_value=0.0, max_value=100.0, step=1.0, key="payer_access")
        competition_drag = st.number_input(tr("Competition drag, % per year"), min_value=0.0, max_value=40.0, step=0.5, key="competition_drag")

    with st.sidebar.expander(bi('03 · Patient model', '03 · 환자 모델'), expanded=False):
        patients = st.number_input(tr("Prevalent / incident patients"), min_value=0, step=1000, key="patients")
        patient_growth = st.number_input(tr("Patient growth, %"), step=0.1, key="patient_growth")
        diagnosis_rate = st.number_input(tr("Diagnosis rate, %"), min_value=0.0, max_value=100.0, step=1.0, key="diagnosis_rate")
        treatment_rate = st.number_input(tr("Treatment rate, %"), min_value=0.0, max_value=100.0, step=1.0, key="treatment_rate")
        eligible_rate = st.number_input(tr("Eligible rate, %"), min_value=0.0, max_value=100.0, step=1.0, key="eligible_rate")
        annual_price = st.number_input(tr("Net annual price per patient"), min_value=0.0, step=100.0, key="annual_price")
        adherence = st.number_input(tr("Adherence / persistence, %"), min_value=0.0, max_value=100.0, step=1.0, key="adherence")
        market_weight = st.slider(tr("Market model weight, %"), min_value=0.0, max_value=100.0, step=5.0, key="market_weight")

    with st.sidebar.expander(bi('04 · Source record', '04 · 출처 기록'), expanded=False):
        source_type = st.selectbox(
            tr("Primary source type"),
            ["SEC EDGAR 10-K / 20-F", "Company Annual Report", "DART / OpenDART", "CMS / HIRA cross-check", "Manual review needed"],
            key="source_type",
        format_func=formatter())
        evidence_url = st.text_input(tr("Evidence URL"), key="evidence_url")
        filing_date = st.text_input(tr("Filing / report date"), key="filing_date")
        accession = st.text_input(tr("Accession / report ID"), key="accession")
        reviewer_note = st.text_area(tr("Reviewer note"), height=110, key="reviewer_note")

    with st.sidebar.expander(bi('05 · Development risk', '05 · 개발 위험'), expanded=False):
        phase = st.selectbox(tr("Clinical phase"), list(PHASE_POS.keys()), key="pipeline_phase", format_func=formatter())
        probability_default = PHASE_POS[phase]
        pipeline = PipelineInput(
            asset=st.text_input(tr("Pipeline asset"), key="pipeline_asset"),
            indication=st.text_input(tr("Pipeline indication"), key="pipeline_indication"),
            phase=phase,
            launch_year=st.number_input(tr("Expected launch year"), min_value=anchor_year, max_value=anchor_year + 15, step=1, key="pipeline_launch_year"),
            probability=st.number_input(tr("Probability of success, %"), min_value=0.0, max_value=100.0, step=0.5, key="pipeline_probability"),
            label_factor=st.number_input(tr("Expected label scope, %"), min_value=0.0, max_value=100.0, step=1.0, key="pipeline_label_factor"),
            economics=st.number_input(tr("Company economics, %"), min_value=0.0, max_value=100.0, step=1.0, key="pipeline_economics"),
            nct=st.text_input(tr("NCT / clinical ID"), key="pipeline_nct"),
            source_type=st.text_input(tr("Clinical source type"), key="pipeline_source_type"),
            evidence_url=st.text_input(tr("Clinical evidence URL"), key="pipeline_evidence_url"),
            note=st.text_area(tr("Clinical evidence note"), height=80, key="pipeline_note"),
        )

    input_data = ForecastInput(
        company=company,
        product=product,
        indication=indication,
        reported_sales=float(reported_sales),
        anchor_year=int(anchor_year),
        current_share=float(current_share),
        market_cagr=float(market_cagr),
        initial_share=float(initial_share),
        peak_share=float(peak_share),
        uptake_speed=float(uptake_speed),
        payer_access=float(payer_access),
        competition_drag=float(competition_drag),
        patients=float(patients),
        patient_growth=float(patient_growth),
        diagnosis_rate=float(diagnosis_rate),
        treatment_rate=float(treatment_rate),
        eligible_rate=float(eligible_rate),
        annual_price=float(annual_price),
        adherence=float(adherence),
        market_weight=float(market_weight),
        source_type=source_type,
        evidence_url=evidence_url,
        filing_date=filing_date,
        accession=accession,
        reviewer_note=reviewer_note,
        currency_label=currency_label,
        revenue_scope=st.session_state.get("revenue_scope", "Illustrative assumption"),
    )
    lookup_matched = bool(st.session_state.get("lookup_matched", False))
    return input_data, pipeline, lookup_matched


def lookup_company_anchor(query: str, year: int, live: bool) -> dict[str, Any]:
    if live:
        return sec_lookup_cached(query, year, None)
    anchor = resolve_builtin_anchor(query, year)
    if anchor is None:
        raise ValueError(f"No built-in reference exists for this company and FY {year}.")
    return dict(anchor)


def render_lookup_panel(input_data: ForecastInput) -> None:
    with st.expander(tr("Official revenue lookup"), expanded=False):
        cols = st.columns([3, 1])
        st.session_state.setdefault("lookup_query", input_data.company or "LLY")
        st.session_state.setdefault("lookup_year", int(input_data.anchor_year))
        query = cols[0].text_input(bi("Company name or ticker", "회사명 / 티커"), key="lookup_query")
        year = cols[1].number_input(tr("FY"), min_value=2000, max_value=2100, step=1, key="lookup_year")
        lookup_mode = st.radio(tr("Lookup mode"), ["Built-in reference anchors (unverified)", "Live SEC lookup"], horizontal=True, format_func=formatter(), key="rf_lookup_mode")
        st.caption(bi(
            "This lookup returns company totals. Product and indication forecasts need revenue evidence with a matching scope.",
            "회사 전체 매출을 조회합니다. 제품·적응증 예측에는 같은 범위의 매출 근거가 필요합니다.",
        ))

        if st.button(tr("Lookup revenue evidence"), type="primary", width="stretch"):
            st.session_state["lookup_matched"] = False
            st.session_state.pop("latest_anchor", None)
            st.session_state.pop("rf_lookup_notice", None)
            live = lookup_mode == "Live SEC lookup"
            try:
                with st.spinner(bi("Looking up annual company revenue…", "회사의 연간 매출을 조회합니다…")):
                    anchor = lookup_company_anchor(query, int(year), live)
                st.session_state["latest_anchor"] = anchor
                st.session_state["pending_anchor"] = anchor
                st.session_state["lookup_matched"] = live
                st.session_state["rf_lookup_notice"] = {
                    "kind": "success",
                    "en": f"Loaded {anchor['name']} FY {anchor['fiscal_year']} as company-total evidence. Product forecasts remain blocked for this scope.",
                    "ko": f"{anchor['name']}의 FY {anchor['fiscal_year']} 자료를 회사 전체 매출 근거로 불러왔습니다. 이 범위로 제품 매출을 예측할 수는 없습니다.",
                }
            except Exception as exc:
                st.session_state["rf_lookup_notice"] = {
                    "kind": "error",
                    "en": f"Lookup failed. Existing forecast inputs are unchanged. {exc}",
                    "ko": f"조회하지 못했습니다. 기존 예측 입력값은 유지됩니다. {exc}",
                }
            else:
                st.rerun()

        notice = st.session_state.get("rf_lookup_notice")
        if notice:
            getattr(st, notice["kind"])(bi(notice["en"], notice["ko"]))
        anchor = st.session_state.get("latest_anchor")
        if anchor:
            st.markdown(tr("#### Latest anchor"))
            c1, c2, c3 = st.columns(3)
            c1.metric(tr("Company"), anchor["name"])
            currency = anchor.get("unit", "USD").split()[0]
            c2.metric(tr("Revenue"), fmt_money(float(anchor["value_millions"]), currency))
            c3.metric(tr("FY / Source"), f"{anchor['fiscal_year']} / {tr(anchor['source_type'])}")
            st.caption(anchor.get("note", ""))
            st.markdown(f"[{bi('Open source', '출처 원문 열기')}]({anchor['source_url']})")


def safe_filename(value: str) -> str:
    cleaned = "".join(ch if ch.isalnum() else "_" for ch in value.strip())
    return "_".join(part for part in cleaned.split("_") if part) or "toxiguard_report"


def strategic_readout(input_data: ForecastInput, pipeline: PipelineInput, pipeline_peak_value: float) -> tuple[str, str]:
    contribution = pipeline_peak_value / input_data.reported_sales if input_data.reported_sales else 0
    risk_factor = (
        clamp(pipeline.probability / 100, 0, 1)
        * clamp(pipeline.label_factor / 100, 0, 1)
        * clamp(pipeline.economics / 100, 0, 1)
    )

    if contribution >= 0.15:
        thesis = "Company-scale growth option"
        watch = "The asset can be financially meaningful, but the thesis depends on label breadth, payer access, and durable differentiation."
    elif contribution >= 0.05:
        thesis = "Portfolio contributor"
        watch = "The asset can matter to portfolio growth, while sensitivity remains concentrated in clinical success and commercial access."
    else:
        thesis = "Optionality / validation case"
        watch = "The asset is best viewed as an option until evidence, label, and economics move closer to approval-ready confidence."

    if risk_factor < 0.2:
        watch += " Current risk adjustment is low, so clinical failure sensitivity is material."
    elif risk_factor < 0.5:
        watch += " Risk adjustment is moderate; stage progression should be tied to updated PoS and evidence quality."
    else:
        watch += " Risk adjustment is relatively high, so execution assumptions become the next diligence focus."
    return thesis, watch


def render_visual_dashboard(
    input_data: ForecastInput,
    pipeline: PipelineInput,
    forecast: pd.DataFrame,
    pipeline_forecast: pd.DataFrame,
) -> None:
    peak = forecast.loc[forecast["Triangulated Forecast"].idxmax()]
    pipeline_peak = pipeline_forecast.loc[pipeline_forecast["Risk-Adjusted Revenue"].idxmax()]
    peak_market = float(forecast["Market Model"].max())
    peak_patient = float(forecast["Patient Model"].max())
    base_tam = float(forecast.iloc[0]["Base TAM"])
    risk_factor = float(pipeline_forecast["Risk Factor"].iloc[0])

    st.markdown("### Visual Evidence Dashboard")
    st.caption("회사 매출 anchor, implied TAM, market model, patient model, pipeline risk를 한 화면에서 비교합니다.")

    bridge_fig = go.Figure(
        go.Bar(
            x=["Sales anchor", "Implied TAM", "Market peak", "Patient peak", "Triangulated peak", "Risk-adjusted peak"],
            y=[
                input_data.reported_sales,
                base_tam,
                peak_market,
                peak_patient,
                float(peak["Triangulated Forecast"]),
                float(pipeline_peak["Risk-Adjusted Revenue"]),
            ],
            marker_color=["#0f766e", "#1f9d8f", "#2563eb", "#60a5fa", "#f59e0b", "#6d4bc3"],
            text=[
                fmt_money(input_data.reported_sales, input_data.currency_label),
                fmt_money(base_tam, input_data.currency_label),
                fmt_money(peak_market, input_data.currency_label),
                fmt_money(peak_patient, input_data.currency_label),
                fmt_money(float(peak["Triangulated Forecast"]), input_data.currency_label),
                fmt_money(float(pipeline_peak["Risk-Adjusted Revenue"]), input_data.currency_label),
            ],
            textposition="outside",
        )
    )
    bridge_fig.update_layout(
        height=370,
        margin=dict(l=10, r=10, t=28, b=10),
        yaxis_title=f"Revenue ({input_data.currency_label} million)",
        showlegend=False,
    )

    patient_row = forecast.loc[forecast["Triangulated Forecast"].idxmax()]
    patient_pool = float(patient_row["Patient Pool"])
    diagnosed = patient_pool * clamp(input_data.diagnosis_rate / 100, 0, 1)
    treated = diagnosed * clamp(input_data.treatment_rate / 100, 0, 1)
    eligible = treated * clamp(input_data.eligible_rate / 100, 0, 1)
    captured = float(patient_row["Treated Patients"])
    funnel_fig = go.Figure(
        go.Funnel(
            y=["Patient pool", "Diagnosed", "Treated", "Eligible", "Access-adjusted / adherent"],
            x=[patient_pool, diagnosed, treated, eligible, captured],
            marker={"color": ["#1d4ed8", "#0f766e", "#168f86", "#6d4bc3", "#f59e0b"]},
            textinfo="value+percent initial",
        )
    )
    funnel_fig.update_layout(height=370, margin=dict(l=10, r=10, t=28, b=10))

    mix_fig = go.Figure(
        go.Pie(
            labels=["Market analog", "Patient model"],
            values=[input_data.market_weight, 100 - input_data.market_weight],
            hole=0.62,
            marker_colors=["#0f766e", "#2563eb"],
            textinfo="label+percent",
        )
    )
    mix_fig.update_layout(height=300, margin=dict(l=10, r=10, t=24, b=10), showlegend=False)

    c1, c2 = st.columns([1.2, 1])
    with c1:
        st.plotly_chart(bridge_fig, width="stretch")
    with c2:
        st.plotly_chart(funnel_fig, width="stretch")

    c3, c4, c5 = st.columns([1, 1, 1])
    c3.plotly_chart(mix_fig, width="stretch")
    c4.metric("Pipeline risk factor", fmt_pct(risk_factor), "PoS x label x economics")
    c5.metric(
        "Contribution vs anchor",
        fmt_pct(float(pipeline_peak["Risk-Adjusted Revenue"]) / input_data.reported_sales if input_data.reported_sales else 0),
        "Risk-adjusted peak / official anchor",
    )


def formula_table(input_data: ForecastInput, forecast: pd.DataFrame) -> pd.DataFrame:
    market_weight = clamp(input_data.market_weight / 100, 0, 1)
    payer_access = clamp(input_data.payer_access / 100, 0, 1)
    adherence = clamp(input_data.adherence / 100, 0, 1)
    rows = []
    for _, row in forecast.iterrows():
        rows.append(
            {
                "Year": f"FY {int(row['Year'])}",
                "TAM build": f"{fmt_money(float(row['Base TAM']), input_data.currency_label)} x CAGR path",
                "Market model": (
                    f"{fmt_money(float(row['Market TAM']), input_data.currency_label)} x "
                    f"{float(row['Adjusted Share']) * 100:.1f}% x {payer_access * 100:.1f}%"
                ),
                "Patient model": (
                    f"{float(row['Addressable Patients']):,.0f} eligible x "
                    f"{float(row['Adjusted Share']) * 100:.1f}% x {adherence * 100:.1f}% x "
                    f"{payer_access * 100:.1f}% access x {input_data.annual_price:,.0f} / 1,000,000"
                ),
                "Triangulated": (
                    f"{market_weight * 100:.0f}% market + {(1 - market_weight) * 100:.0f}% patient = "
                    f"{fmt_money(float(row['Triangulated Forecast']), input_data.currency_label)}"
                ),
            }
        )
    return pd.DataFrame(rows)


def render_calculation_basis(input_data: ForecastInput, forecast: pd.DataFrame, pipeline: PipelineInput) -> None:
    base_tam = float(forecast.iloc[0]["Base TAM"])
    peak = forecast.loc[forecast["Triangulated Forecast"].idxmax()]
    risk_factor = (
        clamp(pipeline.probability / 100, 0, 1)
        * clamp(pipeline.label_factor / 100, 0, 1)
        * clamp(pipeline.economics / 100, 0, 1)
    )

    st.markdown("### Calculation Basis")
    st.caption("예측값이 어떤 공식에서 나왔는지 검증할 수 있도록 핵심 산식을 분리했습니다.")
    f1, f2, f3, f4 = st.columns(4)
    f1.metric("Base TAM", fmt_money(base_tam, input_data.currency_label), "Sales / current share")
    f2.metric("Peak TAM", fmt_money(float(peak["Market TAM"]), input_data.currency_label), f"FY {int(peak['Year'])}")
    f3.metric("Model weighting", f"{input_data.market_weight:.0f}% / {100 - input_data.market_weight:.0f}%", "Market / patient")
    f4.metric("Pipeline risk", fmt_pct(risk_factor), "PoS x label x economics")

    st.markdown(
        f"""
        - **Base TAM** = {fmt_money(input_data.reported_sales, input_data.currency_label)} / {input_data.current_share:.1f}%
        - **Market model** = TAM x adjusted share x payer access
        - **Patient model** = addressable patients x adjusted share x adherence x payer access x net annual price / 1,000,000
        - **Triangulated forecast** = market model x {input_data.market_weight:.0f}% + patient model x {100 - input_data.market_weight:.0f}%
        - **Risk-adjusted pipeline revenue** = triangulated forecast x {pipeline.probability:.1f}% x {pipeline.label_factor:.1f}% x {pipeline.economics:.1f}%
        """
    )
    st.dataframe(formula_table(input_data, forecast), width="stretch", hide_index=True)


def render_insight_report(
    input_data: ForecastInput,
    pipeline: PipelineInput,
    forecast: pd.DataFrame,
    pipeline_forecast: pd.DataFrame,
    confidence: int,
    checks: pd.DataFrame,
) -> None:
    peak = forecast.loc[forecast["Triangulated Forecast"].idxmax()]
    year5 = forecast.iloc[min(4, len(forecast) - 1)]
    pipeline_peak = pipeline_forecast.loc[pipeline_forecast["Risk-Adjusted Revenue"].idxmax()]
    thesis, watch = strategic_readout(input_data, pipeline, float(pipeline_peak["Risk-Adjusted Revenue"]))

    st.markdown("### Insight Report")
    st.caption("회사 현재 매출, 중점 임상, 미래 타겟 시장, risk-adjusted 매출을 한 문장 논리로 연결합니다.")
    st.markdown(
        f"""
        **Strategic readout: {thesis}**

        Using {input_data.company}'s revenue input of **{fmt_money(input_data.reported_sales, input_data.currency_label)}**
        and implied current TAM of **{fmt_money(float(forecast.iloc[0]['Base TAM']), input_data.currency_label)}**, the model estimates
        **Year 5 forecast of {fmt_money(float(year5['Triangulated Forecast']), input_data.currency_label)}** and
        **commercial peak of {fmt_money(float(peak['Triangulated Forecast']), input_data.currency_label)} in FY {int(peak['Year'])}**.

        The linked pipeline case, **{pipeline.asset} / {pipeline.indication}**, produces a
        **risk-adjusted peak of {fmt_money(float(pipeline_peak['Risk-Adjusted Revenue']), input_data.currency_label)}** after applying
        PoS, label scope, and company economics.

        **Watch point:** {watch}
        """
    )

    insight_rows = pd.DataFrame(
        [
            {
                "Question": "What is anchored?",
                "Current answer": f"{input_data.company} reported revenue input: {fmt_money(input_data.reported_sales, input_data.currency_label)}",
                "Review focus": "Confirm source table, units, footnotes, and whether the number is company-, segment-, product-, or indication-level.",
            },
            {
                "Question": "What drives future sales?",
                "Current answer": f"Peak share {input_data.peak_share:.1f}%, payer access {input_data.payer_access:.1f}%, CAGR {input_data.market_cagr:.1f}%",
                "Review focus": "Run sensitivity on peak share, payer access, net price, diagnosis/treatment/eligibility, and competition drag.",
            },
            {
                "Question": "Why the clinical program matters",
                "Current answer": f"{pipeline.phase}, launch FY {pipeline.launch_year}, risk factor {fmt_pct(float(pipeline_forecast['Risk Factor'].iloc[0]))}",
                "Review focus": "Tie PoS to clinical stage, endpoint strength, label scope, safety, and commercial economics.",
            },
            {
                "Question": "Can this be shared externally?",
                "Current answer": f"Metadata completeness {confidence}%; open checks {(checks['Status'] != 'Pass').sum()}",
                "Review focus": "Add accession/report ID and cite official source before presenting as evidence-backed analysis.",
            },
        ]
    )
    st.dataframe(insight_rows, width="stretch", hide_index=True)


def build_html_report(
    input_data: ForecastInput,
    pipeline: PipelineInput,
    forecast: pd.DataFrame,
    pipeline_forecast: pd.DataFrame,
    confidence: int,
    checks: pd.DataFrame,
) -> bytes:
    peak = forecast.loc[forecast["Triangulated Forecast"].idxmax()]
    year5 = forecast.iloc[min(4, len(forecast) - 1)]
    pipeline_peak = pipeline_forecast.loc[pipeline_forecast["Risk-Adjusted Revenue"].idxmax()]
    thesis, watch = strategic_readout(input_data, pipeline, float(pipeline_peak["Risk-Adjusted Revenue"]))
    display_forecast = forecast[
        ["Year", "Market TAM", "Adjusted Share", "Market Model", "Patient Model", "Triangulated Forecast"]
    ].copy()
    display_forecast["Adjusted Share"] = display_forecast["Adjusted Share"].map(lambda value: f"{value * 100:.1f}%")
    display_pipeline = pipeline_forecast[["Year", "Unadjusted Revenue", "Risk Factor", "Risk-Adjusted Revenue"]].copy()
    display_pipeline["Risk Factor"] = display_pipeline["Risk Factor"].map(fmt_pct)

    def esc(value: Any) -> str:
        return html.escape(str(value), quote=True)

    report = f"""
    <!doctype html>
    <html>
    <head>
      <meta charset="utf-8" />
      <title>ToxiGuard Revenue Forecast Report</title>
      <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; color:#102f43; margin:32px; }}
        h1 {{ font-size: 34px; margin-bottom: 4px; }}
        h2 {{ margin-top: 28px; color:#0f766e; }}
        .kicker {{ color:#0f766e; font-weight:800; letter-spacing:.04em; text-transform:uppercase; }}
        .grid {{ display:grid; grid-template-columns: repeat(4, 1fr); gap:12px; margin:18px 0; }}
        .metric {{ border:1px solid #d9e3df; border-radius:10px; padding:14px; background:#f8fbfb; }}
        .metric span {{ display:block; color:#667; font-size:12px; font-weight:700; text-transform:uppercase; }}
        .metric strong {{ display:block; font-size:24px; margin-top:4px; }}
        .box {{ border:1px solid #d9e3df; border-radius:10px; padding:18px; margin:14px 0; }}
        table {{ border-collapse:collapse; width:100%; font-size:13px; }}
        th, td {{ border:1px solid #d9e3df; padding:8px; text-align:left; }}
        th {{ background:#eef7f6; }}
        .note {{ color:#5a6872; font-size:12px; margin-top:24px; }}
      </style>
    </head>
    <body><p><strong>UNVERIFIED SCENARIO:</strong> Metadata completeness is not source verification. Confirm source values, currency, fiscal year, geography and indication before external use.</p>
      <div class="kicker">ToxiGuard Revenue Forecast Intelligence</div>
      <h1>{esc(input_data.company)} · {esc(input_data.product)}</h1>
      <p>{esc(input_data.indication)} · Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}</p>
      <div class="grid">
        <div class="metric"><span>Revenue input</span><strong>{esc(fmt_money(input_data.reported_sales, input_data.currency_label))}</strong><small>FY {input_data.anchor_year}</small></div>
        <div class="metric"><span>Year 5 forecast</span><strong>{esc(fmt_money(float(year5['Triangulated Forecast']), input_data.currency_label))}</strong><small>FY {int(year5['Year'])}</small></div>
        <div class="metric"><span>Commercial peak</span><strong>{esc(fmt_money(float(peak['Triangulated Forecast']), input_data.currency_label))}</strong><small>FY {int(peak['Year'])}</small></div>
        <div class="metric"><span>Risk-adjusted peak</span><strong>{esc(fmt_money(float(pipeline_peak['Risk-Adjusted Revenue']), input_data.currency_label))}</strong><small>metadata completeness {confidence}%</small></div>
      </div>
      <div class="box">
        <h2>Conclusion</h2>
        <p><strong>{esc(thesis)}</strong></p>
        <p>{esc(watch)}</p>
      </div>
      <h2>Calculation Basis</h2>
      <p>Base TAM = revenue input / current share. Market and patient models are triangulated by user-selected weighting (not statistically validated), then adjusted by clinical PoS, label scope, and company economics.</p>
      <h2>Annual Forecast</h2>
      {display_forecast.to_html(index=False)}
      <h2>Pipeline Risk Adjustment</h2>
      {display_pipeline.to_html(index=False)}
      <h2>Evidence Validation</h2>
      {checks.to_html(index=False)}
      <p class="note">Educational analysis only. Confirm source URL, accession/report ID, source table units, footnotes, product scope, and all assumptions before external use.</p>
    </body>
    </html>
    """
    return report.encode("utf-8")


def main() -> None:
    from nora_ui import render
    from sidebar_contact import render_sidebar_contact

    st.set_page_config(
        page_title="ToxiGuard-RF",
        page_icon=str(APP_DIR / "assets" / "toxiguard-icon.png"),
        layout="wide",
        initial_sidebar_state="auto",
    )
    render(sys.modules[__name__])
    render_sidebar_contact()


if __name__ == "__main__":
    main()
