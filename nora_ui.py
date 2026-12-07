"""Bilingual company revenue workspace; source records remain unmodified."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

from chart_theme import CHART_CONFIG, apply_chart_style, company_color, company_marker
from drug_catalog import sales_keys, search_drugs
from drug_search_ui import render as render_drug_search
from finance_analysis import render as render_valuation
from financial_statements_ui import financial_facts, render as render_financial_statements
from geographic_revenue_ui import render as render_geography
from indication_revenue_ui import render as render_indications
from issuer_risk_ui import render as render_risk, render_stress_inputs, render_stress_results
from live_filings_ui import render as render_live_filings, setting
from nora_data import build_comparison, fetch_company_revenue, search_companies
from official_sources_ui import render as render_official_sources
from pipeline_ui import render as render_pipeline
from product_revenue_ui import render as render_products
from rf_i18n import bi
from workspace_visuals import render_company_summary, render_hero, render_shell

DATA_PATH = Path(__file__).parent / 'data' / 'revenue_snapshot.json'


def load_snapshot():
    if not DATA_PATH.exists():
        return {'records': [], 'retrieved_at': ''}
    return json.loads(DATA_PATH.read_text(encoding='utf-8'))


def initialize():
    snapshot = load_snapshot()
    records = st.session_state.setdefault('nora_records', {})
    dates = st.session_state.setdefault('nora_retrieved', {})
    snapshot_dates = snapshot.get('retrieved_at_by_ticker', {})
    missing_records = {}
    for row in snapshot['records']:
        ticker = row['ticker']
        if not records.get(ticker):
            missing_records.setdefault(ticker, []).append(row)
    for ticker, rows in missing_records.items():
        records[ticker] = rows
        dates[ticker] = snapshot_dates.get(ticker, snapshot['retrieved_at'])
    st.session_state.setdefault('nora_selected', ['LLY', 'PFE', 'MRK'])
    st.session_state.setdefault('nora_errors', {})


def company_label(ticker, language=None):
    matches = search_companies(ticker)
    item = next((c for c in matches if c['ticker'] == ticker), None)
    if not item:
        return ticker
    language = language or st.session_state.get('rf_lang','en')
    name = (item.get('name_ko') or item['name']) if language=='ko' else item['name']
    return f"{name} · {ticker}"


def company_formatter():
    language=st.session_state.get('rf_lang','en')
    return lambda ticker:company_label(ticker,language)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_fetch(ticker, user_agent):
    records=fetch_company_revenue(ticker, user_agent=user_agent or None)
    return {'records':records,'retrieved_at':datetime.now(timezone.utc).isoformat()}


def refresh_failure(exc):
    """Return localized messages and whether to pause the remainder of this refresh."""
    if isinstance(exc, requests.exceptions.ProxyError):
        return True, (
            'The deployment proxy could not connect to data.sec.gov. Ask the operator to check outbound access.',
            '배포 환경의 프록시가 data.sec.gov에 연결하지 못했습니다. 운영자에게 외부 접속 허용 설정을 확인해 달라고 요청하세요.',
        )
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        status = exc.response.status_code
        if status == 403:
            return True, (
                'The SEC request was denied (403). Check the deployment’s SEC_USER_AGENT contact and access to data.sec.gov.',
                'SEC 조회가 거부됐습니다(403). 배포 환경의 SEC_USER_AGENT 연락처 설정과 data.sec.gov 접속을 확인하세요.',
            )
        if status == 429:
            return True, ('SEC request limit reached. Please try again later.',
                          'SEC 요청 한도에 도달했습니다. 잠시 후 다시 시도하세요.')
    if isinstance(exc, (requests.Timeout, requests.ConnectionError)):
        return False, ('Unable to connect to SEC. Please try again later.',
                       'SEC에 연결할 수 없습니다. 잠시 후 다시 시도하세요.')
    if exc.__cause__ is not None:
        return refresh_failure(exc.__cause__)
    return False, ('Annual revenue could not be retrieved. Check the company’s original report.',
                   '연간 매출을 가져오지 못했습니다. 회사의 원문 보고서를 확인하세요.')


def refresh_selected():
    user_agent = setting('SEC_USER_AGENT')
    selected = list(st.session_state.nora_selected)
    refreshed = 0
    with st.spinner(bi('Retrieving annual company reports…', '회사별 연간 공시 자료를 조회하고 있습니다…')):
        for index, ticker in enumerate(selected):
            try:
                fetched = cached_fetch(ticker, user_agent)
                rows = fetched['records']
                if not rows:
                    raise ValueError('No annual revenue')
                st.session_state.nora_records[ticker] = rows
                st.session_state.nora_retrieved[ticker] = fetched['retrieved_at']
                st.session_state.nora_errors.pop(ticker, None)
                refreshed += 1
            except Exception as exc:
                pause, messages = refresh_failure(exc)
                remaining = selected[index + 1:]
                if pause and remaining:
                    english, korean = messages
                    skipped = ', '.join(remaining)
                    messages = (
                        f'{english} Remaining requests were paused · {skipped}.',
                        f'{korean} 이번 갱신에서 남은 요청을 중단했습니다 · {skipped}.',
                    )
                    st.session_state.nora_errors.update(dict.fromkeys(selected[index:], messages))
                    break
                st.session_state.nora_errors[ticker] = messages
    if refreshed:
        st.toast(bi(f'{refreshed} annual company reports loaded', f'{refreshed}개 회사의 연간 공시 자료를 불러왔습니다'))


def show_refresh_notices(failures, snapshots):
    for message, outcomes in failures.items():
        with_data = ', '.join(ticker for ticker, has_data in outcomes if has_data)
        without_data = ', '.join(ticker for ticker, has_data in outcomes if not has_data)
        tickers = ', '.join(ticker for ticker, _ in outcomes)
        heading = bi('SEC refresh failed', 'SEC 갱신 실패')
        lines = [f'**{heading} · {tickers}**', message]
        if with_data:
            lines.append(bi(f'Previously loaded data remains visible · {with_data}',
                            f'기존에 불러온 자료를 표시합니다 · {with_data}'))
        if without_data:
            lines.append(bi(f'No stored data available · {without_data}',
                            f'표시할 자료가 없습니다 · {without_data}'))
        st.warning('\n\n'.join(lines))

    if snapshots:
        label = bi('Official report snapshot', '공식 보고서 저장 자료')
        details = [
            bi(f'Checked (UTC) {date} · {", ".join(tickers)}', f'확인일 (UTC) {date} · {", ".join(tickers)}')
            for date, tickers in snapshots.items()
        ]
        scope = bi('These saved annual figures are not a live feed.', '저장된 연간 실적이며 실시간 조회 결과가 아닙니다.')
        st.info('\n\n'.join([f'**{label}**', *details, scope]))


def revenue_rank(rows, currency):
    rows = rows.sort_values('revenue')
    fig = go.Figure(go.Bar(
        x=rows.revenue_billions, y=rows.ticker, orientation='h',
        marker_color=[company_color(ticker) for ticker in rows.ticker],
        texttemplate='%{x:,.2f}', textposition='auto',
        customdata=[
            [company_label(row.ticker), row.fiscal_year, row.period_start, row.period_end]
            for row in rows.itertuples()
        ],
        hovertemplate=(
            f'<b>%{{customdata[0]}}</b><br>FY %{{customdata[1]}} · %{{x:,.3f}} {currency}'
            + bi(' billion', ' 십억')
            + '<br>%{customdata[2]} – %{customdata[3]}<extra></extra>'
        ),
    ))
    apply_chart_style(fig, height=max(250, 120 + len(rows) * 44))
    fig.update_layout(
        title=bi(f'Reported revenue · {currency} billion', f'공시 매출 · {currency} 십억'),
        showlegend=False, bargap=0.38,
    )
    fig.update_xaxes(rangemode='tozero', tickformat=',.3~f')
    fig.update_yaxes(showgrid=False)
    st.plotly_chart(fig, width='stretch', config=CHART_CONFIG, theme=None)


def revenue_history(history):
    metrics = {'revenue_billions': bi('Reported revenue', '공시 매출'),
               'yoy_pct': bi('Year-over-year growth', '전년 대비 성장률')}
    metric = st.radio(bi('Trend metric', '추이 지표'), list(metrics), horizontal=True,
                      format_func=metrics.__getitem__, key='nora_history_metric')
    if history[metric].isna().all():
        st.info(bi('No comparable prior period is available.', '성장률을 계산할 비교 회계기간이 없습니다.'))
        return
    # Percentage growth can share one axis. Amounts must stay in their reporting currency.
    groups = history.groupby('currency', sort=True) if metric == 'revenue_billions' else [('', history)]
    for currency, group in groups:
        unit = bi(f'{currency} billion', f'{currency} 십억') if currency else '%'
        fig = go.Figure()
        for ticker, rows in group.groupby('ticker', sort=True):
            if rows[metric].isna().all():
                continue
            years, values, details = [], [], []
            for row in rows.sort_values('period_end').itertuples():
                fiscal_year = int(row.fiscal_year)
                if years and fiscal_year != years[-1] + 1:
                    years.append(None)
                    values.append(None)
                    details.append([None, None, None])
                years.append(fiscal_year)
                values.append(getattr(row, metric))
                details.append([company_label(ticker), row.period_start, row.period_end])
            color = company_color(ticker)
            fig.add_trace(go.Scatter(
                x=years, y=values, customdata=details, name=ticker, mode='lines+markers',
                connectgaps=False, line=dict(color=color, width=3),
                marker=dict(color=color, size=9, symbol=company_marker(ticker)),
                hovertemplate=f'<b>%{{customdata[0]}}</b><br>FY %{{x}} · %{{y:,.2f}} {unit}'
                              '<br>%{customdata[1]} – %{customdata[2]}<extra></extra>',
            ))
        apply_chart_style(fig, height=358)
        fig.update_layout(title_text=unit if currency else None, yaxis_title=metrics[metric],
                          xaxis_title=bi('Fiscal year', '회계연도'))
        fig.update_xaxes(dtick=1, tickformat='d', showgrid=False)
        fig.update_yaxes(ticksuffix='%' if not currency else '')
        st.plotly_chart(fig, width='stretch', config=CHART_CONFIG, theme=None)


def export_table(df):
    result = df.copy()
    fields = {
        'company': bi('Company','회사'), 'ticker':bi('Ticker','티커'),
        'fiscal_year':bi('Fiscal year','회계연도'), 'period_start':bi('Period start','회계기간 시작'),
        'period_end':bi('Period end','회계기간 종료'), 'revenue':bi('Revenue (original unit)','매출 (원 통화 단위)'),
        'currency':bi('Currency','통화'), 'yoy_pct':bi('YoY (%)','전년 대비 (%)'),
        'source_url':bi('Original report','원문 보고서'), 'filed':bi('Published / filed','발표 / 공시일'),
        'accession':bi('Report ID','보고서 식별번호'), 'concept':bi('Reported item','공시 항목'),
        'taxonomy':bi('Taxonomy','항목 체계'), 'year_basis':bi('Fiscal-year basis','회계연도 기준'),
        'source_kind':bi('Source type','자료 유형'),
        'source_note':bi('Source note','출처 메모'),
        'retrieved_at':bi('Retrieved at (UTC)','자료 확인 시각 (UTC)'),
        'comparability_note':bi('Growth comparison basis','성장률 비교 기준'),
        'yoy_prior_revenue':bi('Prior revenue used for growth','성장률 계산에 사용한 전년 매출'),
        'yoy_prior_source_url':bi('Prior-period source','전년 매출 출처'),
        'cagr_pct': bi('CAGR (%)', '연평균성장률 (%)'),
        'cagr_start_year': bi('CAGR start fiscal year', '연평균성장률 시작 연도'),
        'cagr_start_source_url': bi('CAGR starting-period source', '연평균성장률 시작 연도 출처'),
    }
    value_labels = {
        'official_report_snapshot':bi('Official report snapshot','공식 보고서 저장 자료'),
        'sec_companyfacts':bi('SEC Company Facts','SEC 공시 데이터'),
        'SEC Company Facts':bi('SEC Company Facts','SEC 공시 데이터'),
        'issuer_report':bi('Issuer annual report','발행회사 연차보고서'),
        'issuer_start_year':bi('Issuer fiscal-year starting year','발행회사 회계연도 시작 연도'),
        'issuer_fiscal_year':bi('Issuer fiscal year','발행회사 회계연도'),
        'issuer_calendar_year':bi('Issuer calendar year','발행회사 역년 기준'),
        'derived_period_end_year':bi('Derived from period end','회계기간 종료일에서 산출'),
        'same_filing_comparative':bi('Same-report prior period','같은 보고서의 전년 비교 수치'),
        'consecutive_same_basis':bi('Consecutive periods, same basis','동일 기준의 연속 회계기간'),
        'first_available_period':bi('No earlier annual period','직전 연간 자료 없음'),
        'nonconsecutive_periods':bi('Gap between annual periods','연속 회계기간 아님'),
        'currency_or_concept_changed':bi('Currency or reported item changed','통화 또는 공시 항목 변경'),
        'incompatible_restatement_basis':bi('Restatement basis differs','정정 기준 차이'),
        'nonpositive_prior_revenue':bi('Prior revenue is not positive','전년 매출이 0 이하'),
        'conflicting_comparative_values':bi('Conflicting comparative amounts','전년 비교 수치 불일치'),
    }
    for column in ('source_kind','year_basis','comparability_note'):
        if column in result:
            result[column]=result[column].map(lambda value:value_labels.get(value,value))
    return result[[key for key in fields if key in result]].rename(columns=fields)


def show_results(records):
    df = build_comparison(records)
    if df.empty:
        st.info(bi('Choose a company and retrieve its annual revenue.', '회사를 선택한 뒤 연간 매출을 조회하세요.'))
        return
    years = sorted(df.fiscal_year.astype(int).unique(), reverse=True)
    counts = df.groupby('fiscal_year').ticker.nunique()
    complete = counts[counts == df.ticker.nunique()].index.tolist()
    default_year = max(complete) if complete else years[0]
    c1,c2 = st.columns([1,3])
    with c1:
        if st.session_state.get('nora_year') not in years:
            st.session_state.nora_year = default_year
        year = st.selectbox(
            bi('Comparison fiscal year', '비교 회계연도'), years, key='nora_year',
            help=bi(
                'Company-wide reported revenue may include animal health, devices and collaboration revenue. Growth is not adjusted for currency or acquisitions.',
                '회사 전체 공시 매출에는 동물의약품·의료기기·협업 매출이 포함될 수 있습니다. 성장률은 환율·인수 효과를 조정하지 않은 명목 수치입니다.',
            ),
        )
    with c2:
        st.caption(bi('Consolidated revenue · Reporting currency · Nominal growth',
                      '연결 매출 · 공시 통화 · 명목 성장률'))
    annual = df[df.fiscal_year == year].copy()
    missing = set(st.session_state.nora_selected)-set(annual.ticker)
    if missing:
        st.warning(bi(f'No data for FY{year}: '+', '.join(sorted(missing)),f'{year} 회계연도 자료 없음: '+', '.join(sorted(missing))))
    if annual[['period_start','period_end']].drop_duplicates().shape[0] > 1:
        st.warning(bi('These fiscal years cover different dates. Review each period before interpreting the ranking.',
                      '회사별 회계기간이 다릅니다. 순위를 해석하기 전에 각 회사의 시작일·종료일을 확인하세요.'))
    render_company_summary(annual, df, len(st.session_state.nora_selected))
    focus_products = st.session_state.pop('nora_show_products', False)
    tabs = st.tabs([
        bi('Revenue comparison', '매출 비교'),
        bi('Annual trends', '연간 추이'),
        bi('Sources & download', '출처·다운로드'),
        bi('Major products', '주요 품목'),
        bi('Countries & regions', '국가·지역'),
        bi('Indications', '적응증'),
        bi('Pipeline', '파이프라인'),
        bi('Valuation', '기업가치'),
        bi('Risk', '리스크'),
    ], default=bi('Major products', '주요 품목') if focus_products else None)
    with tabs[0]:
        st.subheader(bi('Compare revenue in the same currency','같은 통화로 매출 비교'))
        if annual.currency.nunique()>1:
            st.info(bi('Currencies are shown separately. No exchange-rate conversion or cross-currency ranking is applied.',
                       '통화별로 나누어 표시합니다. 환율 환산이나 서로 다른 통화 간 순위는 적용하지 않습니다.'))
        for currency, group in annual.groupby('currency',sort=True):
            revenue_rank(group, currency)
        view=annual[['ticker','fiscal_year','period_end','currency','revenue','yoy_pct','cagr_pct',
                     'cagr_start_year','source_url','cagr_start_source_url']].copy()
        view['revenue']=view.revenue/1e9
        view=export_table(view).rename(columns={bi('Revenue (original unit)','매출 (원 통화 단위)'):bi('Revenue (billion)','매출 (십억 단위)')})
        st.dataframe(view, hide_index=True, width='stretch', column_config={
            bi('YoY (%)', '전년 대비 (%)'): st.column_config.NumberColumn(format='%.2f%%'),
            bi('CAGR (%)', '연평균성장률 (%)'): st.column_config.NumberColumn(format='%.2f%%'),
            bi('Revenue (billion)', '매출 (십억 단위)'): st.column_config.NumberColumn(format='%.3f'),
            bi('Original report', '원문 보고서'): st.column_config.LinkColumn(display_text=bi('Open', '열기')),
            bi('CAGR starting-period source', '연평균성장률 시작 연도 출처'):
                st.column_config.LinkColumn(display_text=bi('Open', '열기')),
        })
        st.caption(bi(
            'CAGR uses the earliest revenue in up to five consecutive comparable fiscal years, with at least two year-to-year intervals. Blank growth cells indicate insufficient comparable periods.',
            '연평균성장률은 같은 기준으로 비교할 수 있는 연속 회계연도 최대 5개 중 첫해 매출을 기준으로 계산합니다. 연간 증감 구간이 2개 이상일 때 표시합니다. 빈칸은 비교 가능한 기간이 부족한 경우입니다.',
        ))
    with tabs[1]:
        st.subheader(bi('Revenue over time','연도별 매출 변화'))
        history=df[df.fiscal_year.between(year-4,year)]
        revenue_history(history)
        st.caption(bi('Up to five fiscal years are shown. Point details include the actual reported period dates.',
                      '최대 5개 회계연도를 표시합니다. 각 점에서 실제 공시 회계기간을 확인할 수 있습니다.'))
    with tabs[2]:
        st.subheader(bi('Trace every number to its source','숫자마다 원문 확인'))
        st.caption(bi('Downloaded revenue is in original currency units. Source dates, periods and links travel with the data.',
                      '다운로드 파일의 매출은 원 통화 단위입니다. 회계기간·출처 날짜·원문 링크를 함께 저장합니다.'))
        exported=export_table(df.sort_values(['ticker','fiscal_year'],ascending=[True,False]))
        st.dataframe(exported,hide_index=True,width='stretch',column_config={bi('Original report','원문 보고서'):st.column_config.LinkColumn(display_text=bi('Open source','원문 열기'))})
        st.download_button(bi('Download selected companies (CSV)','선택한 회사 자료 다운로드 (CSV)'),
                           exported.to_csv(index=False).encode('utf-8-sig'),file_name='nora-company-revenue.csv',mime='text/csv')
        for ticker,group in annual.groupby('ticker',sort=False):
            row=group.iloc[0]
            st.markdown(f"**{company_label(ticker)}** · {row.period_start} → {row.period_end}")
            st.link_button(bi('Open original report','원문 보고서 열기'),str(row.source_url))
            st.caption(bi('Retrieved: ','자료 확인: ')+st.session_state.nora_retrieved.get(ticker,'—'))
        render_official_sources(st.session_state.nora_selected)
    tickers = st.session_state.nora_selected
    totals = {
        row['ticker']: row['revenue'] / 1e9
        for row in load_snapshot()['records']
        if row['fiscal_year'] == year and row['currency'] == 'USD'
    }
    with tabs[3]:
        product_query = st.text_input(bi('Filter by ingredient or brand', '성분명·제품명으로 품목 필터'),
                                      max_chars=120, key='product_query')
        keys = sales_keys(search_drugs(product_query, tickers=tickers)) if product_query.strip() else None
        if keys == set():
            st.info(bi('No reported product lines match this name for the selected companies.',
                       '선택한 회사의 공시 매출 품목에서 일치하는 이름이 없습니다.'))
            st.button(bi('Search all medicines', '전체 의약품에서 검색'),
                      on_click=st.session_state.update, kwargs={'nora_mode': 'drugs', 'drug_query': product_query})
        else:
            render_products(tickers, year, totals, product_keys=keys)
    with tabs[4]:
        render_geography(tickers, year)
    with tabs[5]:
        render_indications(tickers, year)
    with tabs[6]:
        pipeline_inputs = render_pipeline(tickers, year)
    facts = financial_facts(tickers, year)
    valuation_totals = {ticker: values['revenue'] for ticker, values in facts.items()}
    with tabs[8]:
        render_risk(tickers)
        render_financial_statements(tickers, year, facts)
        stress_inputs = render_stress_inputs(tickers, year, valuation_totals, pipeline_inputs)
    with tabs[7]:
        scenarios = render_valuation(tickers, year, valuation_totals, pipeline_inputs=pipeline_inputs,
                                     financial_facts=facts, stress_inputs=stress_inputs)
    with tabs[8]:
        render_stress_results(scenarios, year, stress_inputs=stress_inputs, pipeline_inputs=pipeline_inputs)


def render(app):
    # Keep inputs when a workspace's widgets are temporarily absent. Streamlit
    # otherwise removes their keys at the end of the other workspace's run.
    persistent_keys=set(app.scenario_session_defaults(app.SCENARIOS['Custom project'])) | {
        'nora_selected','nora_query','nora_candidate','nora_year','product_chart_metric','product_market',
        'pipeline_indication','product_query','drug_query','drug_revenue_year','drug_revenue_market','drug_revenue_chart_metric',
        'live_filings_source','live_sec_ticker','live_dart_query','live_dart_year',
        'rf_scenario_template','lookup_query','lookup_year','lookup_product','rf_lookup_mode',
    }
    # Case editor values live in a durable dictionary; button/editor widget
    # states must not be assigned through session_state.
    persistent_keys.add('tel_case_strategy')
    persistent_keys.update(key for key in st.session_state
                           if key.startswith(('valuation_growth_', 'valuation_margin_', 'valuation_wacc_')))
    persistent_keys.add('valuation_terminal_growth')
    for key in persistent_keys:
        if key in st.session_state:
            st.session_state[key]=st.session_state[key]
    initialize()
    st.session_state.setdefault('rf_lang','ko')
    st.sidebar.radio('Language / 언어',['ko','en'],format_func=lambda v:'한국어' if v=='ko' else 'English',key='rf_lang',horizontal=True)
    if 'nora_mode' not in st.session_state:
        st.session_state.nora_mode='telmisartan' if st.query_params.get('case')=='telmisartan' else 'companies'
    mode_labels={'companies':bi('Company revenue comparison','회사 매출 비교'),
                 'live_filings':bi('Live company filings','최신 회사 공시'),
                 'drugs':bi('Drug search','의약품 검색'),
                 'forecast':bi('Product revenue scenarios','제품 매출 시나리오'),
                 'telmisartan':bi('Telmisartan case study','Telmisartan 사례 연구')}
    mode=st.sidebar.radio(bi('Workspace','작업 화면'),list(mode_labels),
                          format_func=lambda v:mode_labels[v],key='nora_mode')
    motion = st.sidebar.toggle(
        bi('Screen motion', '화면 모션'), value=True, key='workspace_motion',
        help=bi('The device’s reduced-motion preference takes precedence.', '기기의 모션 감소 설정이 우선합니다.'),
    )
    render_shell(motion)
    if mode=='live_filings':
        render_live_filings([company['ticker'] for company in search_companies('')], company_formatter())
        return
    if mode=='drugs':
        render_drug_search(load_snapshot()['records'])
        return
    if mode=='telmisartan':
        from telmisartan_ui import render as render_case
        render_case(app)
        return
    if mode=='forecast':
        from rf_ui import render as render_forecast
        render_forecast(app,show_language=False)
        return
    render_hero(bi('Pharma company comparison', '제약회사 비교'),
                bi('Compare sales, growth, pipelines and company valuation.',
                   '공시 매출과 성장 품목, 파이프라인, 기업가치를 비교하세요.'))
    st.subheader(bi('Choose companies to compare','비교할 회사 선택'))
    search_col, selection_col = st.columns([1, 1.45])
    query = search_col.text_input(
        bi('Company name or ticker', '회사명 또는 티커'),
        placeholder=bi('Try Pfizer, Eli Lilly, MRK…', '예: 화이자, 일라이 릴리, 머크, PFE'),
        key='nora_query',
        help=bi('Search covers supported SEC filers. Merck means US Merck & Co. (MSD).',
                '지원 목록의 SEC 공시 제약회사를 검색합니다. 머크는 미국 Merck & Co.(MSD)를 뜻합니다.'),
    )
    candidates=search_companies(query)
    if query.strip():
        if candidates:
            choice=search_col.selectbox(bi('Search results','검색 결과'),[c['ticker'] for c in candidates],format_func=company_formatter(),key='nora_candidate')
            if search_col.button(bi('Add to comparison','비교 대상에 추가'),key='nora_add',disabled=choice in st.session_state.nora_selected):
                if len(st.session_state.nora_selected)<6:
                    st.session_state.nora_selected=st.session_state.nora_selected+[choice]
                    st.rerun()
                else:
                    search_col.warning(bi('Compare up to six companies at a time.', '한 번에 최대 6개 회사를 비교할 수 있습니다.'))
        else:
            search_col.info(bi('No SEC match. Look up Korean companies under Live company filings → OpenDART.',
                              'SEC 지원 목록에서 회사를 찾지 못했습니다. 국내 상장사는 최신 회사 공시 → OpenDART에서 조회할 수 있습니다.'))
    options=list(dict.fromkeys([c['ticker'] for c in search_companies('')]+st.session_state.nora_selected))
    selection_col.multiselect(bi('Comparison companies (up to 6)','비교 대상 (최대 6개)'),options,format_func=company_formatter(),max_selections=6,key='nora_selected')
    with selection_col.container(horizontal=True):
        st.button(bi('Retrieve latest SEC data', 'SEC 최신 자료 조회'), key='nora_refresh',
                  type='primary', on_click=refresh_selected, disabled=not st.session_state.nora_selected)
        if st.session_state.nora_selected:
            st.button(
                bi('Open recent filings', '최근 제출 공시 보기'), key='nora_open_live_filings',
                on_click=st.session_state.update,
                kwargs={'nora_mode': 'live_filings', 'live_filings_source': 'sec',
                        'live_sec_ticker': st.session_state.nora_selected[0]},
            )
    records = []
    snapshots = {}
    failures = {}
    for ticker in st.session_state.nora_selected:
        rows=st.session_state.nora_records.get(ticker,[])
        records.extend(dict(row,retrieved_at=st.session_state.nora_retrieved.get(ticker,'')) for row in rows)
        if any(row.get('metadata_warning') for row in rows):
            st.warning(bi(f'{ticker}: Filing metadata could not be loaded. Period-derived years and filing-index links may be used.',
                          f'{ticker}: 공시 메타데이터를 가져오지 못했습니다. 회계기간에서 산출한 연도와 공시 목록 링크가 사용될 수 있습니다.'))
        if any(r.get('source_kind')=='official_report_snapshot' for r in rows):
            reported_date = st.session_state.nora_retrieved.get(ticker, '')[:10]
            snapshots.setdefault(reported_date, []).append(ticker)
        if ticker in st.session_state.nora_errors:
            error = st.session_state.nora_errors[ticker]
            message = error if isinstance(error, str) else bi(*error)
            failures.setdefault(message, []).append((ticker, bool(rows)))
    show_refresh_notices(failures, snapshots)
    show_results(records)
    with st.expander(bi('How this comparison works','비교 기준과 지원 범위')):
        st.markdown(bi('Annual consolidated revenue only. Quarterly figures and forecasts are excluded. Currencies are kept as reported. SEC refresh uses standard revenue tags; companies without usable annual tags show an explicit gap. Historical comparisons may reflect later restatements. Check the source and fiscal dates for changes in business scope.',
                       '연간 연결 매출을 비교하며 분기 실적과 전망치는 제외합니다. 공시 통화를 유지합니다. SEC 갱신은 표준 매출 항목을 사용하며 연간 항목이 없으면 자료 없음으로 표시합니다. 과거 수치는 이후 정정 공시가 반영될 수 있으므로 사업 범위 변경과 회계기간은 원문에서 확인하세요.'))
        st.link_button(bi('SEC data documentation','SEC 데이터 설명'),'https://www.sec.gov/search-filings/edgar-application-programming-interfaces')
