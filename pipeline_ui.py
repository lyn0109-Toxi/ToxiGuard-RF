"""Selected indication-level development disclosures from annual filings."""
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from rf_i18n import bi

SNAPSHOT = Path(__file__).parent / 'data' / 'pipeline_snapshot.json'
COMPETITION = SNAPSHOT.with_name('pipeline_competition.json')

AREAS = {
    'cardiometabolic': ('Cardiometabolic', '심혈관·대사'),
    'immunology': ('Immunology', '면역질환'),
    'infectious': ('Infectious diseases', '감염질환'),
    'neuroscience': ('Neuroscience', '신경과학'),
    'oncology': ('Oncology', '종양'),
}
STAGES = {
    'phase_2': ('Phase 2', '임상 2상'),
    'phase_3': ('Phase 3', '임상 3상'),
    'late_stage': ('Late-stage', '후기 개발'),
    'filed': ('Regulatory filing', '허가 신청'),
}


def program_rows(snapshot):
    return [
        {
            **program,
            'ticker': ticker,
            'as_of': company['as_of'],
            'source_section': company['source_section'],
            'source_url': company['source_url'],
        }
        for ticker, company in snapshot.items()
        for program in company['programs']
    ]


def render_disclosures(rows):
    st.caption(bi(
        'Selected 2025 Form 10-K disclosures. The reference dates and disclosure scopes vary. '
        'Each row represents a candidate and indication or disclosed indication group. '
        'Rows can share a candidate or development partner. “Late-stage” retains the filing’s wording.',
        '2025년 Form 10-K에서 선별한 사례이며 기준일과 공시 범위는 회사별로 다릅니다. '
        '한 행은 후보물질과 공시 적응증 또는 적응증 묶음을 나타냅니다. '
        '같은 후보물질이나 공동개발사가 여러 행에 등장할 수 있습니다. “후기 개발”은 원문 분류를 따릅니다.',
    ))
    area_labels = {key: bi(*title) for key, title in AREAS.items()}
    stage_labels = {key: bi(*title) for key, title in STAGES.items()}
    area_col, stage_col = st.columns(2)
    areas = area_col.multiselect(
        bi('Therapeutic areas', '치료 영역'), sorted({row['area'] for row in rows}),
        format_func=area_labels.__getitem__, key='pipeline_areas',
    )
    stages = stage_col.multiselect(
        bi('Development stages', '개발 단계'), sorted({row['stage'] for row in rows}),
        format_func=stage_labels.__getitem__, key='pipeline_stages',
    )
    query = st.text_input(bi('Search indications', '적응증 검색'), key='pipeline_indication').strip().casefold()
    filtered = [
        row for row in rows
        if (not areas or row['area'] in areas) and (not stages or row['stage'] in stages)
        and (not query or any(query in row[key].casefold() for key in ('indication_en', 'indication_ko')))
    ]
    if not filtered:
        st.info(bi('No disclosures match these filters.', '조건과 일치하는 공시 자료가 없습니다.'))
        return

    frame = pd.DataFrame(filtered)
    labels = {
        'ticker': bi('Company', '회사'),
        'candidate': bi('Candidate', '후보물질'),
        'area': bi('Therapeutic area', '치료 영역'),
        'indication': bi('Indication', '적응증'),
        'stage': bi('Stage as disclosed', '공시 개발 단계'),
        'as_of': bi('Reference date', '기준일'),
        'source_section': bi('Filing section', '공시 항목'),
        'source_url': bi('Form 10-K', 'Form 10-K 원문'),
    }
    view = frame.assign(
        indication=frame[bi('indication_en', 'indication_ko')],
        area=frame.area.map(area_labels),
        stage=frame.stage.map(stage_labels),
    )
    st.dataframe(
        view[list(labels)].rename(columns=labels), width='stretch', hide_index=True,
        column_config={labels['source_url']: st.column_config.LinkColumn(display_text=bi('Open', '열기'))},
    )
    st.download_button(
        bi('Download pipeline comparison (CSV)', '파이프라인 비교 다운로드 (CSV)'),
        frame.to_csv(index=False).encode('utf-8-sig'), file_name='toxiguard-pipeline.csv',
        mime='text/csv', key='pipeline_download',
    )


def matches_indication(row, group):
    return any(term in row['indication_en'].casefold() for term in group['terms'])


def render_competition(selected_rows, all_rows):
    competition = json.loads(COMPETITION.read_text(encoding='utf-8'))
    groups = {key: group for key, group in competition['groups'].items()
              if any(matches_indication(row, group) for row in selected_rows)}
    st.subheader(bi('Marketed products and competing programs', '동일 질환의 시판 제품과 경쟁 후보'))
    if not groups:
        st.info(bi('No curated indication comparison is available for these companies.',
                   '선택한 회사에서 비교할 수 있는 적응증 자료가 없습니다.'))
        return

    names = {key: bi(*group['label']) for key, group in groups.items()}
    key = st.selectbox(bi('Indication or disease group', '적응증·질환군'), list(groups),
                       format_func=names.__getitem__, key='pipeline_comparison_indication')
    group = groups[key]
    st.caption(bi(
        'Selected peers are included even when their companies are outside the current selection. '
        'Patient subgroups, treatment lines and approvals may differ. Check the filing for each product.',
        '선택한 회사 외의 비교 제품도 표시합니다. 환자군, 치료 차수, 허가 범위는 품목마다 다를 수 있으므로 각 공시를 확인하세요.',
    ))
    products = []
    for ticker, product, english, korean in group['products']:
        filed, source = competition['sources'][ticker]
        products.append({
            'ticker': ticker, 'asset': product, 'indication': bi(english, korean),
            'status': bi('Marketed', '시판'), 'date': filed, 'source': source,
        })
    programs = [{
        'ticker': row['ticker'], 'asset': row['candidate'], 'indication': row[bi('indication_en', 'indication_ko')],
        'status': bi(*STAGES[row['stage']]), 'date': row['as_of'], 'source': row['source_url'],
    } for row in all_rows if matches_indication(row, group)]
    columns = {
        'ticker': bi('Company', '회사'), 'asset': bi('Product or program', '시판 제품·후보물질'),
        'indication': bi('Disclosed indication', '공시 적응증'), 'status': bi('Reported status', '공시 상태'),
        'date': bi('Reference date', '기준일'), 'source': bi('Filing', '공시 원문'),
    }
    st.dataframe(pd.DataFrame(products + programs).rename(columns=columns), width='stretch', hide_index=True,
                 column_config={columns['source']: st.column_config.LinkColumn(display_text=bi('Open', '열기'))})


def render_company_scenario(ticker, rows, year):
    candidates = {(row['ticker'], row['candidate'], row['indication_en']): row for row in rows}
    indication = bi('indication_en', 'indication_ko')
    labels = {key: f'{item["ticker"]} · {item["candidate"]} · {item[indication]}'
              for key, item in candidates.items()}
    selected = st.selectbox(bi(f'{ticker} program to model', f'{ticker} 평가 대상 후보'), list(candidates),
                            index=None, format_func=labels.__getitem__, key=f'pipeline_scenario_program_{ticker}')
    if selected is None:
        return {}

    row = candidates[selected]
    stage = bi(*STAGES[row['stage']])
    st.caption(f'{stage} · {row["as_of"]} · {row["source_section"]}')
    st.link_button(bi('Open program filing', '후보 공시 원문 열기'), row['source_url'])
    min_launch = max(year + 1, int(row['as_of'][:4]))
    input_key = '_'.join((*selected, str(year)))
    a, b, c = st.columns(3)
    probability = a.number_input(
        bi('Clinical and regulatory success (%)', '임상·허가 성공확률 (%)'),
        min_value=0.0, max_value=100.0, value=0.0, step=1.0, key=f'pipeline_probability_{input_key}',
    )
    launch_year = b.number_input(
        bi('Assumed launch year', '가정 출시연도'), min_value=min_launch, value=min_launch,
        step=1, key=f'pipeline_launch_{input_key}',
    )
    mature_sales = c.number_input(
        bi('Mature annual sales (USD bn)', '성숙기 연간 매출 (십억 달러)'),
        min_value=0.0, value=0.0, step=0.1, format='%.2f', key=f'pipeline_sales_{input_key}',
    )
    return {row['ticker']: {
        'launch_year': launch_year, 'mature_sales': mature_sales, 'probability': probability / 100,
        'candidate': row['candidate'], 'indication': row['indication_en'],
        'reference_date': row['as_of'], 'source_url': row['source_url'],
    }}


def render_scenario(rows, year):
    st.subheader(bi('Pipeline scenario for enterprise valuation', '기업가치 평가용 파이프라인 시나리오'))
    st.caption(bi(
        'Select up to one program per company. Enter assumed clinical and regulatory success probability, '
        'launch year, and mature annual sales if successful. The filing provides the development stage.',
        '회사별로 최대 한 건을 선택하세요. 임상·허가 성공확률, 예상 출시연도, 성공 시 성숙기 연간 매출은 '
        '직접 가정합니다. 개발 단계는 공시를 따릅니다.',
    ))
    scenarios = {}
    for ticker in dict.fromkeys(row['ticker'] for row in rows):
        scenarios.update(render_company_scenario(ticker, [row for row in rows if row['ticker'] == ticker], year))
    return scenarios


def render(tickers, year=2025):
    st.subheader(bi('Development pipeline by indication', '적응증별 개발 파이프라인'))
    snapshot = json.loads(SNAPSHOT.read_text(encoding='utf-8'))
    all_rows = program_rows(snapshot)
    rows = [row for row in all_rows if row['ticker'] in tickers]
    missing = [ticker for ticker in tickers if ticker not in snapshot]
    if missing:
        names = ', '.join(missing)
        st.info(bi(f'Pipeline coverage unavailable for {names}.', f'파이프라인 자료 미지원 · {names}'))
    if not rows:
        return {}
    render_disclosures(rows)
    render_competition(rows, all_rows)
    return render_scenario(rows, year)
