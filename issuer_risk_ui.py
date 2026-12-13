"""Bilingual, filing-linked comparison of company-specific risk drivers."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from chart_theme import CHART_CONFIG, SCENARIO_COLORS, apply_chart_style
from rf_i18n import bi
from product_revenue_ui import product_comparison


EXPOSURE_REFERENCES = {
    'MRK': (
        'Keytruda', 2029,
        'The primary U.S. Keytruda compound patent expires in December 2028. The FY2025 exposure uses Keytruda sales excluding Keytruda Qlex, which has separate protection.',
        '미국 Keytruda 주요 물질특허는 2028년 12월에 만료됩니다. 2025년 노출액은 별도 특허 보호를 받는 Keytruda Qlex를 제외한 Keytruda 매출입니다.',
        'https://www.sec.gov/Archives/edgar/data/310158/000031015826000063/mrk-20251231.htm#i8a76267127a74bd7861180372b8f2b53_31',
    ),
    'LLY': (
        'Trulicity', 2027,
        'The filing estimates U.S. compound patent and biologics data protection expiry for Trulicity in 2027.',
        '10-K는 Trulicity의 미국 물질특허와 바이오의약품 자료 보호가 2027년에 만료될 것으로 추정합니다.',
        'https://www.sec.gov/Archives/edgar/data/59478/000005947826000013/lly-20251231.htm#ie29e2ff1768b405fafd5fdbb3e5057f6_16',
    ),
    'PFE': (
        'Eliquis', 2028,
        'The settlement permits some U.S. generic Eliquis launches from April 2028. Other entrants may face different dates.',
        '합의에 따라 일부 미국 Eliquis 제네릭의 출시가 2028년 4월부터 허용됩니다. 다른 회사의 출시 시점은 다를 수 있습니다.',
        'https://www.sec.gov/Archives/edgar/data/78003/000007800326000026/pfe-20251231.htm#i8b50a6660a8d4e9ca2cc36f05ea41a36_49',
    ),
}

DEBT_REFERENCES = {
    'MRK': (
        (2.600, 2.700, 2.100, 3.000, 2.700),
        'Long-term debt maturities, rounded in the filing',
        '장기부채 만기액, 공시 반올림 단위',
        'https://www.sec.gov/Archives/edgar/data/310158/000031015826000063/mrk-20251231.htm#i8a76267127a74bd7861180372b8f2b53_172',
    ),
    'LLY': (
        (1.632, 2.516, 3.256, 3.077, 2.132),
        'Notes due by year, at reported carrying amounts',
        '연도별 만기 채권, 공시 장부금액 기준',
        'https://www.sec.gov/Archives/edgar/data/59478/000005947826000013/lly-20251231.htm#ie29e2ff1768b405fafd5fdbb3e5057f6_127',
    ),
    'PFE': (
        (3.000, 2.581, 5.660, 2.631, 6.250),
        'Current principal and senior unsecured note maturities',
        '유동성 대체된 원금과 선순위 무담보 채권 만기액',
        'https://www.sec.gov/Archives/edgar/data/78003/000007800326000026/pfe-20251231.htm#i8b50a6660a8d4e9ca2cc36f05ea41a36_235',
    ),
}

# Merck Note 18 splits 2025 U.S. sales for IV Keytruda and Keytruda Qlex.
EXPOSURE_OVERRIDES = {('MRK', 2025): 18.829}


RISK_DRIVERS = {
    'MRK': {
        'revenue': (
            'Keytruda concentration and changes in Gardasil demand',
            'Keytruda 매출 집중도와 Gardasil 수요 변화',
        ),
        'competition': (
            'Keytruda loss of exclusivity and competing immunotherapies',
            'Keytruda 독점권 만료와 경쟁 면역항암제',
        ),
        'execution': (
            'Launch timing and uptake for products that could offset mature sales',
            '기존 품목 매출을 보완할 신제품의 출시 시점과 시장 침투',
        ),
        'filing': 'https://www.sec.gov/Archives/edgar/data/310158/000031015826000063/mrk-20251231.htm#i8a76267127a74bd7861180372b8f2b53_49',
    },
    'LLY': {
        'revenue': (
            'Exposure to tirzepatide across Mounjaro and Zepbound',
            'Mounjaro와 Zepbound에 공통된 티르제파타이드 의존도',
        ),
        'competition': (
            'Incretin competition, insurance coverage and net pricing',
            '인크레틴 계열 경쟁, 보험 급여와 순판매가격',
        ),
        'execution': (
            'Manufacturing expansion, available supply and capital needs',
            '생산시설 확장, 공급 여력과 설비투자 부담',
        ),
        'filing': 'https://www.sec.gov/Archives/edgar/data/59478/000005947826000013/lly-20251231.htm#ie29e2ff1768b405fafd5fdbb3e5057f6_19',
    },
    'PFE': {
        'revenue': (
            'Comirnaty and Paxlovid demand and seasonality',
            'Comirnaty와 Paxlovid의 수요 변화와 계절성',
        ),
        'competition': (
            'Eliquis pricing and loss-of-exclusivity exposure',
            'Eliquis 약가와 독점권 만료에 따른 매출 영향',
        ),
        'execution': (
            'Seagen integration, oncology launches and debt service',
            'Seagen 통합, 항암제 출시와 부채 상환 부담',
        ),
        'filing': 'https://www.sec.gov/Archives/edgar/data/78003/000007800326000026/pfe-20251231.htm#i8b50a6660a8d4e9ca2cc36f05ea41a36_70',
    },
}


def render(tickers):
    st.subheader(bi('Company risk comparison', '기업 리스크 비교'))
    covered = [ticker for ticker in tickers if ticker in RISK_DRIVERS]
    missing = ', '.join(ticker for ticker in tickers if ticker not in RISK_DRIVERS)
    if missing:
        st.info(bi(f'Risk coverage unavailable for {missing}.', f'{missing}의 기업 리스크 비교 자료가 없습니다.'))
    if not covered:
        return

    rows = {
        'revenue': bi('Revenue exposure', '매출 노출'),
        'competition': bi('Competition and pricing', '경쟁과 약가'),
        'execution': bi('Execution and capital', '사업 실행과 자본'),
    }
    columns = {}
    for ticker in covered:
        company = RISK_DRIVERS[ticker]
        columns[ticker] = {
            **{label: bi(*company[driver]) for driver, label in rows.items()},
            bi('Filing', '공시'): f"[{bi('2025 Form 10-K', '2025년 10-K')}]({company['filing']})",
        }
    with st.container(key='issuer_risk_comparison'):
        st.table(pd.DataFrame(columns), border='horizontal')
    st.caption(bi(
        'Selected review topics. See Item 1A for disclosed risks and Item 7 for operating and financial context in the 2025 filings.',
        '2025년 10-K의 Item 1A에서 공시 리스크를, Item 7에서 사업 및 재무 실적을 확인할 수 있습니다.',
    ))
    st.markdown(bi(
        '**Apply to valuation** · Test the effect of weaker demand or lower prices on revenue growth, and the effect of additional production or launch costs on free cash flow.',
        '**가치평가에 반영** · 수요 감소나 약가 인하가 매출 성장률에 미치는 영향과 생산·출시 비용 증가가 잉여현금흐름에 미치는 영향을 시나리오별로 비교하세요.',
    ))


def render_stress_inputs(tickers, year, company_totals, pipeline_inputs):
    """Collect independent stress assumptions in fiscal years, USD bn and percent."""
    eligible = [ticker for ticker in tickers if company_totals.get(ticker, 0) > 0]
    if not eligible:
        return {}

    sales = {(row['ticker'], row['product']): row for row in product_comparison(eligible, year, company_totals, 'us')}
    inputs = {}
    with st.expander(bi('Edit combined stress assumptions', '복합 스트레스 가정 수정')):
        st.caption(bi(
            'The editable start year, loss rate, price pressure and launch delay are scenario assumptions. '
            'The model applies a full-year loss beginning in the specified year. Where available, FY2025 reported '
            'debt maturities are included, then any additional annual repayment entered here is added.',
            '충격 시작 연도, 매출 손실률, 약가 압박률과 출시 지연은 편집 가능한 시나리오 가정입니다. '
            '충격 시작 연도부터 연 단위로 손실을 적용합니다. 2025년 공시 만기 자료가 있으면 반영하고, '
            '입력한 연간 추가 상환액을 각 예측 연도에 합산합니다.',
        ))
        st.caption(bi(
            'Exclusivity loss equals exposed sales times the loss rate, capped at existing sales. Price pressure then applies to remaining existing sales. Delay shifts the pipeline sales ramp.',
            '독점권 상실에 따른 감소액은 노출 매출에 손실률을 곱해 계산하며, 기존 사업 매출을 상한으로 둡니다. 이후 남은 기존 사업 매출에 약가 압박률을 적용하고, 출시 지연은 파이프라인 매출이 늘어나는 시점을 늦춥니다.',
        ))
        for ticker in eligible:
            st.markdown(f'**{ticker}**')
            exposure = 0.0
            has_exposure_reference = False
            start_year = year + 3
            if ticker in EXPOSURE_REFERENCES:
                product, default_year, timing_en, timing_ko, timing_url = EXPOSURE_REFERENCES[ticker]
                sale = sales.get((ticker, product))
                if sale and sale.get('revenue') is not None:
                    has_exposure_reference = True
                    exposure = round(EXPOSURE_OVERRIDES.get((ticker, year), sale['revenue']), 3)
                    st.caption(bi(
                        f'FY{year} U.S. sales reference for editable exposure · USD {exposure:,.3f} bn · '
                        f'[{product}]({sale["source"]})',
                        f'노출 매출 입력 참고용 {year}년 미국 공시 매출 · {exposure:,.3f}십억 달러 · '
                        f'[{product}]({sale["source"]})',
                    ))
                if year == 2025:
                    start_year = default_year
                    st.caption(bi(timing_en, timing_ko) + ' ' + f"[{bi('Patent disclosures', '특허 공시 원문')}]({timing_url})")

            if not has_exposure_reference:
                st.warning(bi(
                    'No matching disclosed reference amount was loaded for this company and year. The initial 0 is not evidence of no exposure or no risk; verify a source and enter an assumption. An existing session value may be retained; check the input below.',
                    '불러온 자료에서 이 회사와 연도의 공시 참고 금액이 미확인입니다. 최초 0은 노출이나 위험이 없다는 증거가 아닙니다. 출처를 확인한 뒤 직접 입력하세요. 기존 세션 입력값은 유지될 수 있으므로 아래 값을 확인하세요.',
                ))
            elif exposure > company_totals[ticker]:
                st.warning(bi(
                    f'The reported reference is USD {exposure:,.3f} bn, above the company revenue cap of USD {company_totals[ticker]:,.3f} bn. The initial suggested input is capped at USD {company_totals[ticker]:,.3f} bn. An existing session value may be retained; check the input below.',
                    f'공시 참고값 {exposure:,.3f}십억 달러는 회사 총매출 상한 {company_totals[ticker]:,.3f}십억 달러를 초과합니다. 최초 제안 입력값은 상한인 {company_totals[ticker]:,.3f}십억 달러입니다. 기존 세션 입력값은 유지될 수 있으므로 아래 값을 확인하세요.',
                ))

            debt_schedule = {}
            if year == 2025 and ticker in DEBT_REFERENCES:
                amounts, scope_en, scope_ko, source = DEBT_REFERENCES[ticker]
                debt_schedule = dict(zip(range(2026, 2031), amounts))
                schedule = ' · '.join(f'{due}: {amount:.3f}' for due, amount in debt_schedule.items())
                st.caption(bi(
                    f'FY2025 debt reference (USD bn) · {scope_en} · {schedule} · [10-K]({source})',
                    f'2025년말 부채 만기 자료 (십억 달러) · {scope_ko} · {schedule} · [10-K]({source})',
                ))
            if not (pipeline_inputs or {}).get(ticker):
                st.caption(bi('Add a program and forecast sales to test launch delay.',
                              '출시 지연의 영향을 보려면 파이프라인 후보와 예상 매출을 입력하세요.'))

            timing, exposure_col, loss = st.columns(3)
            delay, price, debt = st.columns(3)
            key = f'risk_stress_{ticker}_{year}'
            inputs[ticker] = {
                'exclusivity_year': timing.number_input(
                    bi('Exclusivity loss starts in', '독점권 상실 충격 시작 연도'),
                    min_value=year + 1, value=start_year, step=1, key=f'{key}_year',
                ),
                'exposed_revenue': exposure_col.number_input(
                    bi('Exposed sales (USD bn)', '노출 매출 (십억 달러)'),
                    min_value=0.0, max_value=float(company_totals[ticker]),
                    value=min(exposure, company_totals[ticker]), step=0.1, format='%.3f', key=f'{key}_exposure',
                ),
                'exclusivity_loss_pct': loss.number_input(
                    bi('Loss on exposed sales (%)', '노출 매출 손실률 (%)'),
                    min_value=0.0, max_value=100.0, value=25.0, step=1.0, key=f'{key}_loss',
                ),
                'launch_delay': delay.number_input(
                    bi('Pipeline launch delay (years)', '파이프라인 출시 지연 (년)'),
                    min_value=0, value=1, step=1, key=f'{key}_delay',
                ),
                'price_pressure_pct': price.number_input(
                    bi('Price pressure on existing sales (%)', '기존 제품 약가 압박률 (%)'),
                    min_value=0.0, max_value=100.0, value=5.0, step=1.0, key=f'{key}_price',
                ),
                'debt_due': debt.number_input(
                    bi('Extra annual principal due (USD bn)', '연간 추가 상환액 (십억 달러)') if debt_schedule else
                    bi('Annual principal due (USD bn)', '연간 원금 상환액 (십억 달러)'),
                    min_value=0.0, value=0.0, step=0.1, key=f'{key}_principal',
                ),
                'debt_schedule': debt_schedule,
            }
    return inputs


def _cash_flow_chart(stress):
    st.subheader(bi('FCFF and principal by year', '연도별 FCFF와 원금 상환액'))
    companies = stress['ticker'].drop_duplicates().tolist()
    ticker = companies[0]
    if len(companies) > 1:
        ticker = st.selectbox(bi('Company', '회사'), companies, key='risk_cash_flow_company')
    rows = stress[stress['ticker'] == ticker]
    fig = go.Figure()
    unit = bi('USD bn', '십억 달러')
    hover = '%{fullData.name} %{y:,.2f} ' + unit
    principal_rows = rows[rows['debt_due'].gt(0)]
    if not principal_rows.empty:
        principal_colors = ['#D37F79' if shortfall else '#C9B9DE'
                            for shortfall in principal_rows['principal_shortfall']]
        fig.add_bar(
            x=principal_rows['fiscal_year'], y=principal_rows['debt_due'], width=0.48,
            name=bi('Principal due', '원금 상환액'), marker_color=principal_colors,
            hovertemplate=hover + '<extra></extra>',
        )

    stress_context = []
    for row in rows.itertuples():
        details = []
        if row.base_fcff > 0:
            change = row.fcff / row.base_fcff - 1
            details.append(f"{bi('Versus base', '기준 대비')} {change:+.1%}")
        if pd.notna(row.debt_coverage):
            details.append(f"{bi('Principal coverage', '원금 상환 커버리지')} {row.debt_coverage:.2f}×")
        stress_context.append('<br>' + ' · '.join(details) if details else '')

    series = [
        ('base_fcff', bi('Base FCFF', '기준 FCFF'), SCENARIO_COLORS['base'], 'solid', 'circle'),
        ('fcff', bi('Stress FCFF', '스트레스 FCFF'), SCENARIO_COLORS['stress'], 'dash', 'diamond'),
    ]
    for column, name, color, dash, symbol in series:
        is_stress = column == 'fcff'
        fig.add_scatter(
            x=rows['fiscal_year'], y=rows[column], mode='lines+markers', name=name,
            fill='tonexty' if is_stress else None, fillcolor='rgba(170,53,88,0.12)',
            line=dict(color=color, dash=dash, width=3.4),
            marker=dict(symbol=symbol, size=9, line=dict(color='white', width=1)),
            customdata=stress_context if is_stress else None,
            hovertemplate=hover + ('%{customdata}' if is_stress else '') + '<extra></extra>',
        )

    st.caption(bi(
        'Shading shows the gap between base and stress cash flow. Columns show modeled principal due.',
        '음영은 기준과 스트레스 현금흐름의 차이를, 막대는 모형에 반영한 원금 상환액을 표시합니다.',
    ) if not principal_rows.empty else bi(
        'Shading shows the gap between base and stress cash flow.',
        '음영은 기준과 스트레스 현금흐름의 차이를 표시합니다.',
    ))
    alerts = rows[rows['principal_shortfall'] | rows['fcff_decline']]
    if not alerts.empty:
        triggers = [
            ' · '.join(label for enabled, label in (
                (row.principal_shortfall, bi('Below 1.0× principal coverage', '원금 상환 커버리지 1.0배 미만')),
                (row.fcff_decline, bi('FCFF more than 20% below base', 'FCFF가 기준 대비 20% 넘게 감소')),
            ) if enabled)
            for row in alerts.itertuples()
        ]
        fig.add_scatter(
            x=alerts['fiscal_year'], y=alerts['fcff'],
            mode='markers', name=bi('Review threshold reached', '검토 기준 도달'),
            marker=dict(color='#a62924', symbol='x', size=15, line=dict(color='white', width=1)),
            customdata=triggers, hovertemplate='%{customdata}<extra></extra>',
        )
        st.caption(bi(
            'An × marks a year when stress FCFF falls short of principal or is more than 20% below base FCFF.',
            '× 표시는 스트레스 FCFF가 원금 상환액보다 적거나 기준 FCFF보다 20% 넘게 감소한 연도입니다.',
        ))

    apply_chart_style(fig, height=350, hovermode='x unified')
    fig.update_xaxes(title=bi('Forecast fiscal year', '예측 회계연도'),
                     tickmode='array', tickvals=rows['fiscal_year'])
    fig.update_yaxes(title=unit, rangemode='tozero', zeroline=True)
    st.plotly_chart(fig, width='stretch', config=CHART_CONFIG)


def render_stress_results(results, year, *, stress_inputs=None, pipeline_inputs=None):
    """Compare annual combined stress with the corresponding base forecast."""
    results = results or []
    baseline = {
        (row['ticker'], row['fiscal_year']): row for row in results if row['scenario'] == 'base'
    }
    stress = pd.DataFrame([row for row in results if row['scenario'] == 'stress'])
    if stress.empty:
        return

    st.subheader(bi('Combined stress results', '복합 스트레스 결과'))
    st.caption(bi(
        f'USD billions. EV at FY{year} year-end uses operating cash flows. Debt repayment is reflected in '
        'principal coverage. Coverage below 1.0× means model FCFF falls short of modeled debt due. '
        'For Lilly, reported note carrying amounts proxy for principal. The check excludes interest, cash balances and refinancing. The 15% EV and 20% annual FCFF decline '
        'thresholds are classroom review triggers.',
        f'단위는 십억 달러입니다. {year}년 말 기업가치는 영업 현금흐름으로 계산하며, 원금 상환액은 '
        '원금 상환 커버리지에 반영합니다. 1.0배 미만이면 그해 모형 FCFF가 모형에 반영한 상환액보다 적습니다. '
        '릴리는 공시 채권 장부금액을 원금의 대용치로 사용합니다. 이자, 보유 현금 및 차환은 제외합니다. '
        '기업가치 15% 하락과 연간 FCFF 20% 감소는 수업용 검토 기준입니다.',
    ))
    stress = stress.sort_values(['ticker', 'fiscal_year'])
    matched = [baseline[(row.ticker, row.fiscal_year)] for row in stress.itertuples()]
    stress['base_fcff'] = [row['fcff'] for row in matched]
    stress['base_ev'] = [row['enterprise_value'] for row in matched]
    stress['pipeline_lost'] = [
        base['pipeline_revenue'] - adverse for base, adverse in zip(matched, stress['pipeline_revenue'])
    ]
    stress['cash_after_principal'] = stress['fcff'] - stress['debt_due']
    stress['principal_shortfall'] = stress['debt_coverage'].lt(1)
    stress['fcff_decline'] = stress['base_fcff'].gt(0) & stress['fcff'].lt(stress['base_fcff'] * 0.8)
    summary = stress.drop_duplicates('ticker').assign(
        ev_change=lambda frame: frame['enterprise_value'] - frame['base_ev'],
        ev_change_pct=lambda frame: (frame['ev_change'] / frame['base_ev'].where(frame['base_ev'].gt(0))) * 100,
    )
    summary_labels = {
        'ticker': bi('Company', '회사'),
        'base_ev': bi('Base EV', '기준 기업가치'),
        'enterprise_value': bi('Stress EV', '스트레스 기업가치'),
        'ev_change': bi('EV change', '기업가치 증감액'),
        'ev_change_pct': bi('EV change (%)', '기업가치 증감률 (%)'),
    }
    st.dataframe(
        summary[list(summary_labels)].rename(columns=summary_labels), hide_index=True, width='stretch',
        column_config={label: st.column_config.NumberColumn(format='%.1f%%' if key == 'ev_change_pct' else '%.2f')
                       for key, label in summary_labels.items() if key != 'ticker'},
    )

    for impact in summary[summary['ev_change_pct'] <= -15].itertuples():
        st.warning(bi(
            f'{impact.ticker} · At FY{year} year-end, stress EV is {-impact.ev_change_pct:.1f}% '
            f'below base (USD {-impact.ev_change:.2f} bn lower). Review which operating assumption drives the gap.',
            f'{impact.ticker} · {year}년 말 스트레스 기업가치는 기준 대비 {-impact.ev_change_pct:.1f}% '
            f'낮습니다 ({-impact.ev_change:.2f}십억 달러 감소). 가치 차이가 큰 원인이 된 영업 가정을 검토하세요.',
        ))

    for ticker, rows in stress.groupby('ticker', sort=False):
        horizon = int(rows['fiscal_year'].max())
        assumptions = (stress_inputs or {}).get(ticker, {})
        shock_year = assumptions.get('exclusivity_year', 0)
        if shock_year > horizon and assumptions.get('exposed_revenue') and assumptions.get('exclusivity_loss_pct'):
            st.info(bi(
                f'{ticker} · The FY{shock_year} exclusivity shock falls after the FY{horizon} forecast horizon.',
                f'{ticker} · {shock_year}년 독점권 상실 충격은 {horizon}년까지의 예측 기간 이후에 발생합니다.',
            ))
        pipeline = (pipeline_inputs or {}).get(ticker, {})
        if pipeline.get('mature_sales') and pipeline.get('probability'):
            launch_year = pipeline['launch_year'] + assumptions.get('launch_delay', 0)
            if launch_year > horizon:
                st.info(bi(
                    f'{ticker} · The stress launch in FY{launch_year} falls after the FY{horizon} forecast horizon.',
                    f'{ticker} · 스트레스 시나리오의 {launch_year}년 출시는 {horizon}년까지의 예측 기간 이후입니다.',
                ))
        shortfalls = rows[rows['principal_shortfall']]
        if not shortfalls.empty:
            first = shortfalls.iloc[0]
            first_year = int(first['fiscal_year'])
            gap = -first['cash_after_principal']
            st.warning(bi(
                f'{ticker} · FY{first_year} is the first year below 1.0× principal coverage '
                f'({first["debt_coverage"]:.2f}×, USD {gap:.2f} bn gap). Review debt due and financing needs in that year.',
                f'{ticker} · {first_year}년에 원금 상환 커버리지가 처음 1.0배 미만입니다 '
                f'({first["debt_coverage"]:.2f}배, {gap:.2f}십억 달러 부족). 해당 연도의 만기액과 자금 조달 필요액을 검토하세요.',
            ))
        if (rows['debt_due'] == 0).all():
            st.caption(bi(f'{ticker} · Enter a positive annual principal to test coverage.',
                          f'{ticker} · 커버리지를 보려면 연간 원금 상환액에 양수를 입력하세요.'))
        annual_hits = rows[rows['fcff_decline']]
        if not annual_hits.empty:
            first = annual_hits.iloc[0]
            first_year = int(first['fiscal_year'])
            decline = (1 - first['fcff'] / first['base_fcff']) * 100
            st.warning(bi(
                f'{ticker} · FY{first_year} FCFF first falls more than 20% below base ({decline:.1f}%). '
                'Compare the exclusivity, pricing and launch effects below to identify the largest sales impact.',
                f'{ticker} · {first_year}년에 FCFF가 처음 기준 대비 20% 넘게 감소합니다 ({decline:.1f}%). '
                '아래 표에서 독점권·약가·출시 지연 중 매출 영향이 가장 큰 항목을 확인하세요.',
            ))

    _cash_flow_chart(stress)
    annual_labels = {
        'ticker': bi('Company', '회사'),
        'fiscal_year': bi('Year', '연도'),
        'product_loss': bi('Exclusivity sales loss', '독점권 상실 매출 감소'),
        'price_loss': bi('Price-driven sales loss', '약가 인하 매출 감소'),
        'pipeline_lost': bi('Pipeline sales loss vs base', '기준 대비 파이프라인 매출 감소'),
        'base_fcff': bi('Base FCFF', '기준 FCFF'),
        'fcff': bi('Stress FCFF', '스트레스 FCFF'),
        'debt_due': bi('Principal due', '원금 상환액'),
        'cash_after_principal': bi('FCFF less principal', 'FCFF에서 원금 차감'),
        'debt_coverage': bi('Principal coverage', '원금 상환 커버리지'),
    }
    st.dataframe(
        stress[list(annual_labels)].rename(columns=annual_labels), hide_index=True, width='stretch',
        column_config={
            annual_labels[key]: st.column_config.NumberColumn(format='%.2f')
            for key in annual_labels if key not in ('ticker', 'fiscal_year', 'debt_coverage')
        } | {annual_labels['debt_coverage']: st.column_config.NumberColumn(format='%.2fx')},
    )
