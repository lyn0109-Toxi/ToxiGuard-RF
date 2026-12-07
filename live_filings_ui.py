"""On-demand company profiles and recent filings from official registries."""
import os
import re
from datetime import date, datetime, timezone

import pandas as pd
import streamlit as st

import opendart_source as dart
from nora_data import DEFAULT_NORA_USER_AGENT
from rf_i18n import bi
from sec_company_source import SecCompanySourceError, fetch_company_information
from workspace_visuals import render_hero


def setting(name):
    """Read application credentials from deployment settings."""
    fallback = os.getenv(name, '')
    try:
        return str(st.secrets.get(name) or fallback).strip()
    except (FileNotFoundError, st.errors.StreamlitSecretNotFoundError):
        return fallback.strip()


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def retrieved(timestamp):
    st.caption(bi(f'Last retrieved (UTC) · {timestamp}', f'마지막 조회 (UTC) · {timestamp}'))


def company_profile(fields):
    st.subheader(bi('Company profile', '회사 기본정보'))
    details = [(bi(en, ko), value) for en, ko, value in fields if value]
    if details:
        st.dataframe(pd.DataFrame(details, columns=[bi('Field', '항목'), bi('Value', '값')]),
                     hide_index=True, width='stretch')


def recent_filings(rows):
    st.subheader(bi('Recent filings', '최근 공시'))
    if not rows:
        st.info(bi('The registry returned no recent filings.', '공시 데이터베이스에서 최근 공시를 찾지 못했습니다.'))
        return
    filed_label = bi('Filed', '접수일')
    report_label = bi('Filing', '공시')
    period_label = bi('Report date', '보고 기준일')
    link_label = bi('Original filing', '공시 원문')
    frame = pd.DataFrame([{
        filed_label: row['filed'], report_label: row['report'],
        period_label: row.get('period') or None, link_label: row['url'],
    } for row in rows])
    if frame[period_label].isna().all():
        frame = frame.drop(columns=period_label)
    st.dataframe(frame, hide_index=True, width='stretch',
                 column_config={link_label: st.column_config.LinkColumn(display_text=bi('Open', '열기'))})


def sec_error(exc):
    choices = {
        'proxy': bi('The proxy could not reach data.sec.gov.', '프록시가 data.sec.gov에 연결하지 못했습니다.'),
        'timeout': bi('SEC did not respond in time.', 'SEC 응답 시간이 초과되었습니다.'),
        'rate_limited': bi('SEC rate limited the request. Try again later.', 'SEC 조회 한도에 도달했습니다. 잠시 후 다시 시도하세요.'),
        'forbidden': bi('SEC denied access. Check the configured SEC contact and network.', 'SEC가 요청을 거부했습니다. SEC 연락처와 네트워크 설정을 확인하세요.'),
        'invalid_response': bi('SEC returned an unexpected response.', 'SEC 응답 형식을 확인할 수 없습니다.'),
    }
    return choices.get(exc.kind, bi('Could not retrieve the company from SEC.', 'SEC 회사 공시를 불러오지 못했습니다.'))


def render_sec(tickers, company_formatter):
    ticker = st.selectbox(bi('Company name or ticker', '회사명 또는 티커'), tickers,
                          format_func=company_formatter, key='live_sec_ticker')
    cache = st.session_state.setdefault('live_sec_results', {})
    failed = False
    if st.button(bi('Retrieve SEC filings', 'SEC 공시 불러오기'), type='primary', key='live_sec_refresh'):
        with st.spinner(bi('Reading SEC EDGAR…', 'SEC EDGAR에서 조회 중…')):
            try:
                cache[ticker] = fetch_company_information(
                    ticker, setting('SEC_USER_AGENT') or DEFAULT_NORA_USER_AGENT, limit=15,
                )
            except SecCompanySourceError as exc:
                st.warning(sec_error(exc))
                failed = True
    result = cache.get(ticker)
    if result is None:
        return
    if failed:
        st.caption(bi('Showing the last successful lookup for this company.', '이 회사의 마지막 성공 조회 결과를 표시합니다.'))
    retrieved(result['retrieved_at'])
    profile = result['profile']
    company_profile([
        ('Company', '회사', profile.get('name')),
        ('CIK', 'CIK', profile.get('cik')),
        ('Tickers', '티커', ', '.join(profile.get('tickers', []))),
        ('Exchanges', '거래소', ', '.join(profile.get('exchanges', []))),
        ('Industry (SIC)', '산업 분류 (SIC)', profile.get('sic_description')),
        ('Fiscal year-end (MMDD)', '결산일 (월일)', profile.get('fiscal_year_end')),
        ('Jurisdiction', '설립 관할', profile.get('incorporation')),
    ])
    st.link_button(bi('SEC Submissions source', 'SEC 제출 데이터 원문'), result['source_url'])
    recent_filings([{
        'filed': row['filing_date'], 'report': row['form'], 'period': row['report_date'],
        'url': row['document_url'] or row['source_url'],
    } for row in result['filings']])


def dart_error(exc):
    code = exc.code
    if code in {'010', '011', '012', '901', 'missing_key'}:
        return bi('Check the OpenDART API key and IP access in deployment settings.',
                  '배포 설정의 OpenDART API 키와 IP 허용 설정을 확인하세요.')
    if code == '013':
        return bi('OpenDART returned no data for this request.', '이 요청에 해당하는 OpenDART 자료가 없습니다.')
    if code == '020':
        return bi('The OpenDART request quota was reached.', 'OpenDART 조회 한도에 도달했습니다.')
    if code in {'network', 'proxy', 'timeout', 'http_403'}:
        return bi('OpenDART is unreachable. Check access to opendart.fss.or.kr.',
                  'OpenDART에 연결할 수 없습니다. opendart.fss.or.kr 접속 허용 설정을 확인하세요.')
    return bi('Could not retrieve OpenDART data.', 'OpenDART 자료를 불러오지 못했습니다.')


def dart_company_picker(key):
    query = st.text_input(bi('Korean company name, stock code or DART corp code',
                             '한국 회사명·종목코드·DART 고유번호'),
                          placeholder=bi('Example: 셀트리온 or a six-digit ticker',
                                         '예: 셀트리온, 068270 또는 DART 8자리 고유번호'),
                          max_chars=80, key='live_dart_query').strip()
    if re.fullmatch(r'[0-9]{8}', query):
        return query
    if st.button(bi('Search OpenDART companies', 'OpenDART 회사 검색'), key='live_dart_search',
                 disabled=not query):
        with st.spinner(bi('Reading the OpenDART company directory…', 'OpenDART 기업 목록 조회 중…')):
            try:
                candidates = dart.search_companies(query, key)
            except dart.OpenDartError as exc:
                st.warning(dart_error(exc))
            else:
                st.session_state.live_dart_matches = (query, candidates)
    term, candidates = st.session_state.get('live_dart_matches', ('', []))
    if not query or term != query:
        return None
    if not candidates:
        st.info(bi('No listed company matched this name or ticker.', '회사명·종목코드와 일치하는 상장사를 찾지 못했습니다.'))
        return None
    labels = {row['corp_code']: f"{row['corp_name']} · {row['stock_code']}" for row in candidates}
    return st.selectbox(bi('Search results', '검색 결과'), list(labels),
                        format_func=labels.__getitem__, key='live_dart_corp')


def annual_dart(result):
    year = result['fiscal_year']
    st.subheader(bi(f'FY{year} consolidated financial statements', f'{year}년 연결재무제표'))
    if not result['metrics']:
        st.info(bi('No matching consolidated annual statements were returned.',
                   '선택 연도의 연결재무제표 자료가 없습니다.'))
        return
    labels = {
        'revenue': bi('Revenue', '매출액'),
        'operating_profit': bi('Operating profit', '영업이익'),
        'net_income': bi('Net income', '당기순이익'),
        'assets': bi('Total assets', '자산총계'),
        'liabilities': bi('Total liabilities', '부채총계'),
    }
    name = bi('Company financials', '재무 항목')
    amount = bi('Reported amount', '공시 금액')
    currency = bi('Currency', '통화')
    source = bi('Original filing', '공시 원문')
    rows = [{
        name: labels[key],
        amount: format(row['value'], ','),
        currency: row.get('currency') or None,
        source: row['source_url'],
    } for key, row in result['metrics'].items()]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width='stretch',
                 column_config={source: st.column_config.LinkColumn(display_text=bi('Open', '열기'))})
    st.caption(bi('Amounts use the units and currency returned by OpenDART.',
                  '금액은 OpenDART 연결재무제표의 원 단위와 통화를 따릅니다.'))


def render_dart():
    st.link_button(bi('OpenDART portal', 'OpenDART 공식 포털'), 'https://opendart.fss.or.kr/')
    key = setting('OPENDART_API_KEY')
    if not key:
        st.info(bi('Set OPENDART_API_KEY in the deployment secrets to enable API lookups.',
                   'OpenDART API 조회를 사용하려면 배포 환경의 보안 설정에 OPENDART_API_KEY를 등록하세요.'))
        return
    corp_code = dart_company_picker(key)
    if not corp_code:
        return
    latest_year = datetime.now(timezone.utc).year - 1
    year = st.selectbox(bi('Annual filing year', '재무제표 사업연도'), range(latest_year, 2014, -1),
                        key='live_dart_year')
    results = st.session_state.setdefault('live_dart_results', {})
    failures = set()
    if st.button(bi('Retrieve OpenDART filings', 'OpenDART 공시 불러오기'), type='primary', key='live_dart_refresh'):
        operations = (
            (('profile', corp_code), bi('Company profile', '회사 기본정보'), dart.fetch_company, (corp_code, key)),
            (('filings', corp_code), bi('Recent filings', '최근 공시'), dart.fetch_filings, (corp_code, key)),
            (('annual', corp_code, year), bi('Annual financials', '연결재무제표'), dart.fetch_annual, (corp_code, year, key)),
        )
        with st.spinner(bi('Reading official OpenDART data…', 'OpenDART 공시 조회 중…')):
            for lookup, title, fetch, args in operations:
                try:
                    response = fetch(*args)
                except dart.OpenDartError as exc:
                    st.warning(f'{title} · {dart_error(exc)}')
                    failures.add(lookup)
                    if lookup[0] == 'profile':
                        break
                else:
                    results[lookup] = (utc_now(), response)

    profile, filings, annual = (results.get(lookup) for lookup in (
        ('profile', corp_code), ('filings', corp_code), ('annual', corp_code, year),
    ))
    if failures and any((profile, filings, annual)):
        st.caption(bi('Each section shows its own last successful retrieval time.',
                      '각 항목에 마지막으로 조회에 성공한 시각을 표시합니다.'))
    if profile:
        timestamp, result = profile
        retrieved(timestamp)
        company_profile([
            ('Company', '회사', result.get('corp_name')),
            ('Stock code', '종목코드', result.get('stock_code')),
            ('DART company code', 'DART 고유번호', result.get('corp_code')),
            ('CEO', '대표자', result.get('ceo_nm')),
            ('Fiscal year-end month', '결산월', result.get('acc_mt')),
        ])
    if filings:
        timestamp, rows = filings
        retrieved(timestamp)
        recent_filings([{
            'filed': date.fromisoformat(row['rcept_dt']).isoformat(),
            'report': row['report_nm'], 'url': row['source_url'],
        } for row in rows])
    if annual:
        timestamp, result = annual
        retrieved(timestamp)
        annual_dart(result)


def render(tickers, company_formatter):
    render_hero(bi('Live company filings', '최신 회사 공시'))
    providers = {'sec': 'SEC EDGAR', 'dart': 'OpenDART'}
    provider = st.radio(bi('Official source', '공시 출처'), list(providers), horizontal=True,
                        format_func=providers.__getitem__, key='live_filings_source')
    st.caption(bi(
        'Retrieve the latest records published by the selected registry. Filing dates and the lookup time are shown separately.',
        '선택한 기관에 공개된 최신 공시를 조회합니다. 공시 접수일과 조회 시각을 구분해 표시합니다.',
    ))
    if provider == 'sec':
        render_sec(tickers, company_formatter)
    else:
        render_dart()
