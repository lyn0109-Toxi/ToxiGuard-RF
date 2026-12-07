"""Official report and registry links with the applicable data scope."""
import streamlit as st

from rf_i18n import bi

REPORTS = {
    'MRK': ('2025 Form 10-K · Merck IR',
            'https://www.merck.com/wp-content/uploads/sites/124/2026/02/MRK-12.31.2025-10K-FINAL.pdf#page=79'),
    'LLY': ('2025 Form 10-K · Lilly IR',
            'https://investor.lilly.com/static-files/0d64699c-0cc7-490e-9152-b2ba1de08634#page=57'),
    'PFE': ('Form 10-K · Pfizer IR', 'https://investors.pfizer.com/financials/annual-reports/default.aspx'),
}

SOURCES = (
    (
        'Financial filings', '금융 공시',
        'DART and EDINET offer annual filings and consolidated financial statements. Their APIs require registration.',
        '한국 DART와 일본 EDINET에서 사업보고서와 연결재무제표를 확인할 수 있습니다. API 사용에는 등록이 필요합니다.',
        (('DART', 'https://dart.fss.or.kr/'), ('OpenDART', 'https://opendart.fss.or.kr/'),
         ('EDINET', 'https://disclosure2.edinet-fsa.go.jp/')),
    ),
    (
        'Drug approvals', '의약품 허가',
        'Use each regulator’s label to link products, ingredients and approved indications by jurisdiction and date.',
        '관할 지역과 허가 기준일별로 제품명·성분·승인 적응증을 확인할 수 있습니다.',
        (('Drugs@FDA', 'https://www.accessdata.fda.gov/scripts/cder/daf/'),
         ('EMA', 'https://www.ema.europa.eu/en/medicines'), ('MFDS', 'https://nedrug.mfds.go.kr/')),
    ),
    (
        'Clinical trial registries', '임상시험 등록자료',
        'Use trial IDs, sponsor, phase and status as pipeline evidence. A candidate can have several trials.',
        '시험 ID·스폰서·개발 단계·모집 상태를 파이프라인 근거로 활용할 수 있습니다. 후보물질 하나에 여러 시험이 연결될 수 있습니다.',
        (('ClinicalTrials.gov', 'https://clinicaltrials.gov/data-api/api'),
         ('WHO ICTRP', 'https://trialsearch.who.int/')),
    ),
    (
        'Payer claims', '보험 청구',
        'Use CMS and HIRA for payer spending or utilization under their dataset definitions. Report these figures separately from manufacturer revenue.',
        'CMS와 HIRA 자료는 정의에 따라 보험 지출이나 사용량을 보여줍니다. 제조사 매출과 구분해서 표시합니다.',
        (('CMS', 'https://www.cms.gov/data-research/statistics-trends-and-reports/cms-drug-spending'),
         ('HIRA', 'https://opendata.hira.or.kr/home.do')),
    ),
)


def render(tickers):
    with st.expander(bi('Official sources besides SEC', 'SEC 외 공식 자료')):
        st.caption(bi(
            'These are reference links. Automatic company revenue refresh uses SEC Company Facts.',
            '아래 링크에서 원문을 열 수 있습니다. 앱의 회사 매출 자동 갱신은 SEC Company Facts를 사용합니다.',
        ))
        reports = (REPORTS[ticker] for ticker in tickers if ticker in REPORTS)
        references = ' · '.join(f'[{label}]({url})' for label, url in reports)
        issuer_scope = bi(
            'Use audited consolidated statements for company revenue and cash flow. For product and geography, check each reported table’s scope.',
            '회사 매출·현금흐름은 감사받은 연결재무제표에서 확인하고, 품목·지역별 수치는 기업이 공시한 표의 범위를 확인합니다.',
        )
        issuer_title = bi('Company annual reports', '기업 IR 연차보고서')
        st.markdown(f'**{issuer_title}** · {issuer_scope} {references}'.rstrip())
        for en, ko, scope_en, scope_ko, links in SOURCES:
            references = ' · '.join(f'[{label}]({url})' for label, url in links)
            st.markdown(f'**{bi(en, ko)}** · {bi(scope_en, scope_ko)} {references}')
