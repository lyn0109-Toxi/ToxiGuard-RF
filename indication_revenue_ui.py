"""Link reported product totals to selected indications without allocating revenue."""
import pandas as pd
import streamlit as st

from product_revenue_ui import product_comparison
from rf_i18n import bi

# Selected indications in the FY2025 10-K product and approval disclosures.
# Indication coverage can vary by country and can change during the sales period.
INDICATIONS = {
    'breast': ('Breast cancer', '유방암', {('LLY', 'Verzenio'), ('PFE', 'Ibrance')}),
    'lung': ('Non-small cell lung cancer', '비소세포폐암', {('MRK', 'Keytruda')}),
    'diabetes': ('Type 2 diabetes', '제2형 당뇨병', {
        ('LLY', 'Mounjaro'), ('LLY', 'Trulicity'), ('LLY', 'Jardiance'), ('MRK', 'Januvia / Janumet'),
    }),
    'obesity': ('Obesity / weight management', '비만·체중 관리', {('LLY', 'Mounjaro'), ('LLY', 'Zepbound')}),
    'covid': ('COVID-19', '코로나19', {('MRK', 'Lagevrio'), ('PFE', 'Comirnaty'), ('PFE', 'Paxlovid')}),
    'hpv': ('HPV-related disease prevention', 'HPV 관련 질환 예방', {('MRK', 'Gardasil / Gardasil 9')}),
    'pah': ('Pulmonary arterial hypertension', '폐동맥고혈압', {('MRK', 'Winrevair')}),
    'rsv': ('RSV prevention', 'RSV 감염 예방', {('PFE', 'Abrysvo')}),
}
INDICATION_SOURCE = {
    'MRK': 'https://www.sec.gov/Archives/edgar/data/310158/000031015826000063/mrk-20251231.htm',
    'LLY': 'https://www.sec.gov/Archives/edgar/data/59478/000005947826000013/lly-20251231.htm#ie29e2ff1768b405fafd5fdbb3e5057f6_16',
    'PFE': 'https://www.sec.gov/Archives/edgar/data/78003/000007800326000026/pfe-20251231.htm#f-3082',
}


def render(tickers, year):
    st.subheader(bi('Revenue of products associated with an indication', '적응증 관련 제품의 매출과 성장'))
    records = product_comparison(tickers, year, {})
    coverage = {(row['ticker'], row['product']) for row in records}
    options = {key: bi(english, korean) for key, (english, korean, products) in INDICATIONS.items()
               if coverage & products}
    if not options:
        st.info(bi(f'No indication-linked product records are available for FY{year}.',
                   f'{year}년 적응증과 연결된 품목 자료가 없습니다.'))
        return

    selected = st.selectbox(bi('Indication', '적응증'), list(options), format_func=options.__getitem__,
                            key='revenue_indication')
    st.caption(bi(
        'These are full product or product-family sales from the fiscal-year filing, including any other uses. '
        'The filings do not allocate these amounts to individual indications. A product may appear in multiple filters.',
        '각 수치는 다른 사용 목적을 포함하는 제품 또는 제품군 전체 공시 매출입니다. 개별 적응증에 배분된 매출은 공시되지 않았습니다. '
        '한 제품이 여러 적응증에 표시될 수 있습니다.',
    ))
    related = INDICATIONS[selected][2]
    rows = [{
        'ticker': row['ticker'], 'product': row['product'], 'revenue': row['revenue'],
        'growth': row['growth'], 'indication_source': INDICATION_SOURCE[row['ticker']],
        'revenue_source': row['source'],
    } for row in records if (row['ticker'], row['product']) in related]

    labels = {
        'ticker': bi('Company', '회사'), 'product': bi('Product', '품목'),
        'revenue': bi('Full product revenue (USD bn)', '제품 전체 매출 (십억 달러)'),
        'growth': bi('Full product YoY', '제품 전체 매출 성장률'),
        'indication_source': bi('Indication source', '적응증 출처'),
        'revenue_source': bi('Revenue source', '매출 출처'),
    }
    st.dataframe(pd.DataFrame(rows).rename(columns=labels), hide_index=True, width='stretch',
                 column_config={
                     labels['revenue']: st.column_config.NumberColumn(format='%.3f'),
                     labels['growth']: st.column_config.NumberColumn(format='%+.1f%%'),
                     labels['indication_source']: st.column_config.LinkColumn(display_text=bi('Open', '열기')),
                     labels['revenue_source']: st.column_config.LinkColumn(display_text=bi('Open', '열기')),
                 })
