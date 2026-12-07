"""A medicine catalog with links to available product-level financial disclosures."""
import pandas as pd
import streamlit as st

from drug_catalog import normalize_name, sales_keys, search_drugs
from product_revenue_ui import render as render_products
from rf_i18n import bi

MAX_RESULTS = 30


def render(company_records):
    st.markdown(f'<div class="nora-hero"><h1>{bi("Drug search", "의약품 검색")}</h1></div>',
                unsafe_allow_html=True)
    query = st.text_input(
        bi('Active ingredient or brand name', '성분명 또는 제품명'),
        placeholder=bi('Examples: tirzepatide, Keytruda, Ozempic', '예: 티르제파타이드, 키트루다, 오젬픽'),
        max_chars=120,
        key='drug_query',
    )
    st.caption(bi(
        'Search FDA listings and filing-linked product names. Korean aliases are available for selected medicines.',
        'FDA 목록과 공시 출처가 연결된 제품명을 검색합니다. 주요 의약품은 한글 성분명·제품명으로도 찾을 수 있습니다.',
    ))
    if not query.strip():
        return
    if len(normalize_name(query).replace(' ', '')) < 2:
        st.info(bi('Enter at least two letters or digits.', '글자나 숫자를 두 자 이상 입력하세요.'))
        return

    matches = search_drugs(query)
    if not matches:
        st.info(bi('No medicines in the catalog match this name.', '현재 의약품 목록에서 일치하는 이름을 찾지 못했습니다.'))
        return
    shown = matches[:MAX_RESULTS]
    if len(matches) > MAX_RESULTS:
        st.caption(bi(f'Showing the first {MAX_RESULTS} of {len(matches)} matches.',
                      f'검색 결과 {len(matches)}건 중 상위 {MAX_RESULTS}건을 표시합니다.'))

    labels = {
        'brand': bi('Brand', '제품명'),
        'ingredients': bi('Active ingredients', '성분명'),
        'product': bi('Linked SEC revenue line', '연결된 공시 매출 항목'),
        'source': bi('Medicine source', '의약품 출처'),
    }
    rows = [{
        'brand': record['brand'],
        'ingredients': ' + '.join(record['ingredients']),
        'product': f"{record['product']} · {record['ticker']}" if 'product' in record else '—',
        'source': record['source_url'],
    } for record in shown]
    st.dataframe(pd.DataFrame(rows).rename(columns=labels), hide_index=True, width='stretch',
                 column_config={labels['source']: st.column_config.LinkColumn(display_text=bi('Open', '열기'))})
    if any(record.get('case') == 'telmisartan' for record in shown):
        st.button(bi('Open Telmisartan case study', 'Telmisartan 사례 연구 열기'),
                  on_click=st.session_state.update, kwargs={'nora_mode': 'telmisartan'})
    keys = sales_keys(shown)
    if not keys:
        st.info(bi('No linked SEC product revenue for these results.',
                   '검색 결과에 연결된 SEC 품목 매출 자료가 없습니다.'))
        return

    st.caption(bi(
        'Some filings report brands together. Each linked revenue line is shown once at its reported scope.',
        '연차보고서가 여러 브랜드를 묶어 공시하는 경우, 해당 매출을 공시 범위 그대로 한 번 표시합니다.',
    ))
    tickers = sorted({ticker for ticker, _ in keys})
    years = sorted({row['fiscal_year'] for row in company_records if row['ticker'] in tickers}, reverse=True)
    year = st.selectbox(bi('Product sales fiscal year', '품목 매출 회계연도'), years, key='drug_revenue_year')
    st.button(
        bi('Compare companies linked to these results', '검색 결과에 연결된 회사 비교'),
        key='drug_to_company_comparison',
        on_click=st.session_state.update,
        kwargs={'nora_mode': 'companies', 'nora_selected': tickers, 'nora_year': year,
                'product_query': query, 'nora_show_products': True},
    )
    totals = {
        row['ticker']: row['revenue'] / 1e9 for row in company_records
        if row['fiscal_year'] == year and row['currency'] == 'USD'
    }
    render_products(tickers, year, totals, product_keys=keys, key_prefix='drug_revenue')
