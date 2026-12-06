"""Historical cash generation, research investment and debt measures from 10-Ks."""
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from rf_i18n import bi

SNAPSHOT = Path(__file__).parent / 'data' / 'financial_statements_snapshot.json'


def financial_facts(tickers, year):
    """Selected fiscal-year financials in USD billions with filing provenance."""
    snapshot = json.loads(SNAPSHOT.read_text(encoding='utf-8'))
    if year not in snapshot['years']:
        return {}

    index = snapshot['years'].index(year)
    facts = {}
    for ticker in tickers:
        values = snapshot['companies'].get(ticker)
        if values is None:
            continue
        revenue = values['revenue'][index]
        operating_cash = values['operating_cash'][index]
        capex = values['capex'][index]
        cash_after_capex = operating_cash - capex
        short_debt = values['current_borrowings'][index]
        debt = short_debt + values['long_term_debt'][index] if short_debt is not None else None
        facts[ticker] = {
            'revenue': revenue / 1000, 'period_end': f'{year}-12-31',
            'operating_cash': operating_cash / 1000, 'capex': capex / 1000,
            'cash_after_capex': cash_after_capex / 1000, 'cash_margin': cash_after_capex / revenue * 100,
            'research_intensity': values['research_expense'][index] / revenue * 100,
            'debt': debt / 1000 if debt is not None else None,
            'debt_to_cash_flow': debt / operating_cash if debt is not None and operating_cash > 0 else None,
            'source': values['source'],
        }
    return facts


def render(tickers, year, facts=None):
    st.subheader(bi('Cash generation and financial risk', '현금창출력과 재무 리스크'))
    facts = financial_facts(tickers, year) if facts is None else facts
    if not facts:
        st.info(bi(f'No financial statement snapshot for FY{year}.', f'{year}년 재무제표 저장 자료가 없습니다.'))
        return

    st.caption(bi(
        'Cash after capital expenditure equals operating cash flow less purchases of property and equipment. Debt includes current borrowings and long-term debt. R&D follows each issuer’s reported expense line.',
        '투자지출 후 현금흐름은 영업현금흐름에서 유형자산 취득액을 뺀 값입니다. 차입금에는 단기·장기차입금을 포함합니다. R&D는 각 회사가 공시한 비용 항목을 사용합니다.',
    ))
    if all(values['debt'] is None for values in facts.values()):
        st.caption(bi('The FY2025 filings provide comparable balance sheets for FY2024 and FY2025.',
                      '2025년 Form 10-K 연결 재무상태표의 차입금 비교 자료는 2024년과 2025년에 제공됩니다.'))
    missing = ', '.join(ticker for ticker in tickers if ticker not in facts)
    if missing:
        st.info(bi(f'No financial statement snapshot · {missing}', f'재무제표 저장 자료 없음 · {missing}'))

    labels = {
        'ticker': bi('Company', '회사'),
        'operating_cash': bi('Operating cash flow (USD bn)', '영업현금흐름 (십억 달러)'),
        'capex': bi('Capital expenditure (USD bn)', '투자지출 (십억 달러)'),
        'cash_after_capex': bi('Cash after capex (USD bn)', '투자지출 후 현금흐름 (십억 달러)'),
        'cash_margin': bi('Cash after capex / revenue', '투자지출 후 현금흐름률'),
        'research_intensity': bi('Reported R&D / revenue', '매출 대비 공시 R&D'),
        'debt_to_cash_flow': bi('Debt / operating cash flow', '차입금 / 영업현금흐름'),
        'source': bi('Original filing', '공시 원문'),
    }
    config = {
        labels[field]: st.column_config.NumberColumn(format='%.3f')
        for field in ('operating_cash', 'capex', 'cash_after_capex')
    }
    for field in ('cash_margin', 'research_intensity'):
        config[labels[field]] = st.column_config.NumberColumn(format='%.1f%%')
    config[labels['debt_to_cash_flow']] = st.column_config.NumberColumn(format='%.2fx')
    config[labels['source']] = st.column_config.LinkColumn(display_text=bi('Open', '열기'))
    records = [dict(values, ticker=ticker) for ticker, values in facts.items()]
    st.dataframe(pd.DataFrame(records)[list(labels)].rename(columns=labels),
                 hide_index=True, width='stretch', column_config=config)
