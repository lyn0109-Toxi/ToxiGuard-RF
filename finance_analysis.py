"""Compare annual operating scenarios and discounted enterprise value."""

from math import isfinite

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from chart_theme import CHART_CONFIG, SCENARIO_COLORS, apply_chart_style, company_color
from rf_i18n import bi

FORECAST_YEARS = 5
PIPELINE_RAMP_YEARS = 3
SCENARIO_MARKS = {
    'downside': ('dot', 'triangle-down'),
    'base': ('solid', 'circle'),
    'upside': ('dash', 'triangle-up'),
}


def _discount_cash_flows(cash_flows, wacc, terminal_growth):
    if wacc <= 0 or not -1 < terminal_growth < wacc:
        raise ValueError("WACC must be positive and greater than terminal growth.")
    discounted = [
        cash_flow / (1 + wacc) ** year
        for year, cash_flow in enumerate(cash_flows, start=1)
    ]
    terminal_pv = discounted[-1] * (1 + terminal_growth) / (wacc - terminal_growth)
    return discounted, terminal_pv


def discounted_cash_flow(revenue, growth, cash_flow_margin, wacc, terminal_growth):
    """Return enterprise value and discounted terminal value, with decimal rates."""
    inputs = (revenue, growth, cash_flow_margin, wacc, terminal_growth)
    if not all(isfinite(value) for value in inputs):
        raise ValueError("DCF inputs must be finite.")
    if revenue <= 0 or growth <= -1 or not 0 <= cash_flow_margin <= 1:
        raise ValueError("Use positive revenue, growth above -100%, and an FCFF margin of 0% to 100%.")

    cash_flows = [revenue * (1 + growth) ** year * cash_flow_margin
                  for year in range(1, FORECAST_YEARS + 1)]
    discounted, terminal_pv = _discount_cash_flows(cash_flows, wacc, terminal_growth)
    return sum(discounted) + terminal_pv, terminal_pv


def project_scenario(ticker, year, initial_revenue, years, scenario, rates, pipeline=None,
                     stress=None, debt_schedule=None):
    """Project annual cash flows from USD billions and decimal operating rates.

    Stress percentages are optional. The stress scenario adds assumed principal
    payments to the reported schedule used for the FY2025 anchor.
    """
    growth, margin, wacc, terminal_growth = rates
    pipeline = pipeline or {}
    stress = stress or {}
    launch_year = pipeline.get('launch_year', year + years + 1) + stress.get('launch_delay', 0)
    mature_pipeline_sales = pipeline.get('mature_sales', 0.0) * pipeline.get('probability', 0.0)
    exclusivity_year = stress.get('exclusivity_year', year + years + 1)
    annual_product_loss = stress.get('exposed_revenue', 0.0) * stress.get('exclusivity_loss_pct', 0.0) / 100
    pressure = stress.get('price_pressure_pct', 0.0) / 100
    debt_schedule = (debt_schedule or {}) if year == 2025 else {}
    extra_debt_due = stress.get('debt_due', 0.0)
    prior_revenue = initial_revenue
    rows = []

    for step in range(1, years + 1):
        fiscal_year = year + step
        organic_revenue = initial_revenue * (1 + growth) ** step
        product_loss = min(organic_revenue, annual_product_loss) if fiscal_year >= exclusivity_year else 0.0
        price_loss = (organic_revenue - product_loss) * pressure
        launch_fraction = min(max(fiscal_year - launch_year + 1, 0), PIPELINE_RAMP_YEARS) / PIPELINE_RAMP_YEARS
        pipeline_revenue = mature_pipeline_sales * launch_fraction
        revenue = organic_revenue - product_loss - price_loss + pipeline_revenue
        fcff = revenue * margin
        reported_debt_due = debt_schedule.get(fiscal_year)
        debt_due = (reported_debt_due or 0.0) + extra_debt_due
        rows.append({
            'ticker': ticker, 'scenario': scenario, 'anchor_year': year,
            'fiscal_year': fiscal_year, 'anchor_revenue': initial_revenue,
            'revenue': revenue, 'revenue_growth': 100 * (revenue / prior_revenue - 1) if prior_revenue > 0 else None,
            'fcff': fcff, 'pipeline_revenue': pipeline_revenue,
            'product_loss': product_loss, 'price_loss': price_loss,
            'existing_sales_growth_pct': growth * 100, 'fcff_margin_pct': margin * 100,
            'discount_rate': wacc * 100, 'terminal_growth': terminal_growth * 100,
            'pipeline_candidate': pipeline.get('candidate'), 'pipeline_indication': pipeline.get('indication'),
            'pipeline_reference_date': pipeline.get('reference_date'), 'pipeline_source': pipeline.get('source_url'),
            'pipeline_success_pct': pipeline['probability'] * 100 if pipeline else None,
            'pipeline_mature_sales': pipeline.get('mature_sales'),
            'modeled_launch_year': launch_year if pipeline else None,
            'exclusivity_loss_year': stress.get('exclusivity_year'),
            'exposed_sales': stress.get('exposed_revenue'),
            'exclusivity_loss_pct': stress.get('exclusivity_loss_pct'),
            'price_pressure_pct': stress.get('price_pressure_pct'),
            'reported_debt_due': reported_debt_due, 'extra_debt_due': extra_debt_due,
            'debt_due': debt_due, 'debt_coverage': fcff / debt_due if debt_due > 0 else None,
        })
        prior_revenue = revenue

    discounted, terminal_pv = _discount_cash_flows([row['fcff'] for row in rows], wacc, terminal_growth)
    enterprise_value = sum(discounted) + terminal_pv
    for row, present_value in zip(rows, discounted):
        row.update(discounted_fcff=present_value, discounted_terminal_value=None,
                   enterprise_value=enterprise_value)
    rows[-1]['discounted_terminal_value'] = terminal_pv
    return rows


def rate_input(container, label, key, default, lower, upper):
    st.session_state.setdefault(key, default)
    value = container.number_input(label, min_value=lower, max_value=upper, value=None,
                                   step=0.5, key=key)
    return (default if value is None else value) / 100


def _scenario_names():
    return {
        'downside': bi('Downside', '하방'),
        'base': bi('Base', '기준'),
        'upside': bi('Upside', '상방'),
    }


def _tint(color, opacity):
    red, green, blue = bytes.fromhex(color.lstrip('#'))
    return f'rgba({red},{green},{blue},{opacity})'


def _valuation_range(rows):
    scenarios = _scenario_names()
    tickers = [row['ticker'] for row in rows]
    unit = bi('USD bn', '십억 달러')
    fig = go.Figure()
    for scenario in ('downside', 'upside'):
        fig.add_scatter(
            x=[value for row in rows for value in (row['base'], row[scenario], None)],
            y=[value for ticker in tickers for value in (ticker, ticker, None)],
            mode='lines', line_color=_tint(SCENARIO_COLORS[scenario], 0.27), line_width=10,
            legendgroup=scenario, showlegend=False, hoverinfo='skip',
        )

    for scenario, name in scenarios.items():
        is_base = scenario == 'base'
        details = []
        for row in rows:
            if is_base:
                context = f"{bi('EV / sales', '기업가치 / 매출')} {row['multiple']:.2f}×"
                if row['terminal_share'] is not None:
                    context += f"<br>{bi('Terminal value share', '계속가치 비중')} {row['terminal_share']:.1f}%"
            else:
                change = row[scenario] - row['base']
                context = f"{bi('Versus base', '기준 대비')} {change:+,.2f} {unit}"
                if row['base'] > 0:
                    context += f" ({change / row['base']:+.1%})"
            details.append(context)

        fig.add_scatter(
            x=[row[scenario] for row in rows], y=tickers,
            mode='markers+text' if is_base else 'markers', name=name, legendgroup=scenario,
            marker=dict(
                color=SCENARIO_COLORS[scenario], symbol=SCENARIO_MARKS[scenario][1],
                size=15 if is_base else 12, line=dict(color='white', width=1.5),
            ),
            text=[f"{row['base']:,.1f}" for row in rows] if is_base else None,
            textposition='top center', textfont=dict(color=SCENARIO_COLORS['base'], size=13),
            customdata=details,
            hovertemplate='%{y} · %{fullData.name}<br>%{x:,.2f} ' + unit + '<br>%{customdata}<extra></extra>',
        )
    apply_chart_style(fig, height=220 + 38 * len(tickers))
    fig.update_layout(legend_groupclick='togglegroup')
    fig.update_xaxes(title=bi('Enterprise value (USD bn)', '기업가치 (십억 달러)'), rangemode='tozero')
    fig.update_yaxes(categoryorder='array', categoryarray=tickers[::-1], showgrid=False)
    st.plotly_chart(fig, width='stretch', config=CHART_CONFIG)


def _valuation_table(rows):
    labels = {
        'ticker': bi('Company', '회사'),
        'revenue': bi('Revenue (USD bn)', '기준 매출 (십억 달러)'),
        'downside': bi('Downside EV', '하방 기업가치'),
        'base': bi('Base EV', '기준 기업가치'),
        'upside': bi('Upside EV', '상방 기업가치'),
        'multiple': bi('Base EV / sales', '기준 기업가치 / 매출'),
        'terminal_share': bi('Terminal value share', '계속가치 비중'),
        'downside_loss': bi('EV downside', '기업가치 하락률'),
    }
    number_config = {
        labels[field]: st.column_config.NumberColumn(format='%.2f')
        for field in ('revenue', 'downside', 'base', 'upside')
    }
    number_config[labels['multiple']] = st.column_config.NumberColumn(format='%.2fx')
    for field in ('terminal_share', 'downside_loss'):
        number_config[labels[field]] = st.column_config.NumberColumn(format='%.1f%%')
    st.caption(bi('Scenario enterprise value in USD billions', '시나리오별 기업가치 · 십억 달러'))
    _valuation_range(rows)
    st.dataframe(pd.DataFrame(rows).rename(columns=labels), hide_index=True, width='stretch',
                 column_config=number_config)


def _trajectory(frame, metric, metric_label, scenarios):
    fig = go.Figure()
    unit = bi('USD bn', '십억 달러')
    metric_context = bi('Sales growth', '매출 성장률') if metric == 'revenue' else bi('FCFF margin', 'FCFF 마진')
    context_key = 'revenue_growth' if metric == 'revenue' else 'fcff_margin_pct'
    for ticker, company in frame.groupby('ticker', sort=False):
        color = company_color(ticker)
        for scenario in ('downside', 'upside', 'base'):
            rows = company[company['scenario'] == scenario].sort_values('fiscal_year')
            dash, mark = SCENARIO_MARKS[scenario]
            is_base = scenario == 'base'
            fig.add_scatter(
                x=rows['fiscal_year'], y=rows[metric], mode='lines+markers', name=ticker,
                legendgroup=ticker, showlegend=is_base,
                fill='tonexty' if scenario == 'upside' else None, fillcolor=_tint(color, 0.11),
                line=dict(color=color, dash=dash, width=3.5 if is_base else 1.7),
                marker=dict(symbol=mark, size=8 if is_base else 6, line=dict(color='white', width=0.8)),
                customdata=rows[[context_key, 'discount_rate']],
                hovertemplate=(f'{ticker} · {scenarios[scenario]}<br>'
                               + '%{x:.0f} · %{y:,.2f} ' + unit + '<br>'
                               + metric_context + ' %{customdata[0]:.1f}% · WACC %{customdata[1]:.1f}%<extra></extra>'),
            )
    apply_chart_style(fig, height=385)
    fig.update_layout(legend_groupclick='togglegroup')
    fig.update_xaxes(title=bi('Forecast fiscal year', '예측 회계연도'),
                     tickmode='array', tickvals=sorted(frame['fiscal_year'].unique()))
    fig.update_yaxes(title=metric_label, rangemode='tozero')
    st.caption(bi(
        'Shading spans downside to upside. The solid line is base, and the dotted and dashed boundaries are downside and upside. Select a company in the legend to toggle all three scenarios.',
        '음영은 하방에서 상방까지의 범위입니다. 실선은 기준, 점선과 파선은 각각 하방과 상방입니다. 범례에서 회사를 선택하면 세 시나리오를 함께 켜거나 끌 수 있습니다.',
    ))
    st.plotly_chart(fig, width='stretch', config=CHART_CONFIG)


def _annual_view(annual_rows, year):
    st.subheader(bi('Annual scenario forecasts', '시나리오별 연간 전망'))
    frame = pd.DataFrame(row for row in annual_rows if row['scenario'] != 'stress')
    scenarios = _scenario_names()
    metrics = {'revenue': bi('Sales', '매출'), 'fcff': bi('FCFF', '기업 잉여현금흐름')}
    metric = st.radio(bi('Chart metric', '그래프 지표'), list(metrics), horizontal=True,
                      format_func=metrics.__getitem__, key='valuation_chart_metric')
    labels = {
        'ticker': bi('Company', '회사'),
        'scenario': bi('Scenario', '시나리오'),
        'fiscal_year': bi('Forecast fiscal year', '예측 회계연도'),
        'revenue': bi('Sales (USD bn)', '매출 (십억 달러)'),
        'revenue_growth': bi('Sales growth (%)', '매출 성장률 (%)'),
        'pipeline_revenue': bi('Pipeline sales (USD bn)', '파이프라인 매출 (십억 달러)'),
        'fcff': bi('FCFF (USD bn)', 'FCFF (십억 달러)'),
        'discounted_fcff': bi('Discounted FCFF (USD bn)', 'FCFF 현재가치 (십억 달러)'),
        'discounted_terminal_value': bi('Discounted terminal value (USD bn)', '계속가치 현재가치 (십억 달러)'),
    }
    _trajectory(frame, metric, labels[metric], scenarios)
    frame['scenario'] = frame['scenario'].map(scenarios)
    st.dataframe(frame[list(labels)].rename(columns=labels), hide_index=True, width='stretch',
                 column_config={
                     labels[field]: st.column_config.NumberColumn(format='%.1f%%' if field == 'revenue_growth' else '%.2f')
                     for field in ('revenue', 'revenue_growth', 'pipeline_revenue', 'fcff',
                                   'discounted_fcff', 'discounted_terminal_value')
                 })
    st.download_button(
        bi('Download annual scenarios (CSV)', '연간 시나리오 다운로드 (CSV)'),
        pd.DataFrame(annual_rows).to_csv(index=False).encode('utf-8-sig'),
        file_name=f'toxiguard-finance-scenarios-fy{year}.csv', mime='text/csv', key='annual_finance_download',
    )


def _sensitivity_view(annual_rows, tickers):
    with st.expander(bi('Sensitivity to WACC and terminal growth', 'WACC·영구성장률 민감도')):
        ticker = st.selectbox(bi('Company', '회사'), tickers, key='valuation_sensitivity_ticker')
        base_rows = [row for row in annual_rows if row['ticker'] == ticker and row['scenario'] == 'base']
        cash_flows = [row['fcff'] for row in base_rows]
        wacc = base_rows[0]['discount_rate'] / 100
        terminal_growth = base_rows[0]['terminal_growth'] / 100

        sensitivity = {}
        wacc_label = 'WACC'
        for discount_rate in (wacc - 0.01, wacc, wacc + 0.01):
            cells = {}
            for growth_rate in (terminal_growth - 0.01, terminal_growth, terminal_growth + 0.01):
                value = None
                if discount_rate > 0 and growth_rate < discount_rate:
                    discounted, terminal_pv = _discount_cash_flows(cash_flows, discount_rate, growth_rate)
                    value = sum(discounted) + terminal_pv
                cells[f'{growth_rate:.1%}'] = value
            sensitivity[f'{discount_rate:.1%}'] = cells
        frame = pd.DataFrame.from_dict(sensitivity, orient='index').rename_axis(wacc_label).reset_index()
        st.caption(bi(
            'Enterprise value in USD billions. Columns show terminal growth. Values require WACC above terminal growth.',
            '단위는 십억 달러입니다. 열은 영구성장률을 나타냅니다. WACC가 영구성장률보다 큰 경우에 값을 표시합니다.',
        ))
        st.dataframe(frame, width='stretch', hide_index=True,
                     column_config={column: st.column_config.NumberColumn(format='%.2f')
                                    for column in frame.columns if column != wacc_label})


def render(tickers, year, company_totals, pipeline_inputs=None, financial_facts=None, stress_inputs=None):
    """Render valuation and return the annual model rows for risk comparison."""
    st.subheader(bi('Enterprise value and downside risk', '기업가치와 하방 리스크'))
    eligible = [ticker for ticker in tickers if company_totals.get(ticker, 0) > 0]
    missing = ', '.join(ticker for ticker in tickers if ticker not in eligible)
    if missing:
        st.info(bi(f'No eligible USD revenue anchor in FY{year} for {missing}.',
                   f'{year}년 기준 달러 매출 자료 없음 · {missing}'))
    if not eligible:
        return []

    st.caption(bi(
        f'Valuation date is the close of FY{year}. The model combines archived revenue, '
        'later filing snapshots and current assumptions for a retrospective classroom exercise.',
        f'평가 기준은 {year} 회계연도 말입니다. 저장된 매출, 이후 시점의 공시 자료, 현재 입력한 가정을 '
        '사용해 과거 기준연도의 가치를 계산하는 수업용 모형입니다.',
    ))
    assumptions = {}
    with st.expander(bi('Edit valuation assumptions', '기업가치 평가 가정 수정')):
        st.caption(bi(
            'Defaults are illustrative. Enter sales growth for the existing business excluding any separately modeled pipeline revenue.',
            '기본값은 수업용 예시입니다. 기존 사업의 성장률에는 별도로 추가하는 파이프라인 매출을 제외하세요.',
        ))
        left, right = st.columns(2)
        years = left.selectbox(bi('Projection years', '예측 기간 (년)'), [3, 4, 5], index=2, key='valuation_years')
        terminal_growth = rate_input(right, bi('Terminal growth (%)', '영구성장률 (%)'),
                                     'valuation_terminal_growth', 2.0, -5.0, 6.0)
        for ticker in eligible:
            st.markdown(f'**{ticker}**')
            facts = (financial_facts or {}).get(ticker, {})
            cash_margin = facts.get('cash_margin')
            if cash_margin is not None:
                st.caption(bi(
                    f'FY{year} operating cash flow less capital expenditure / sales was {cash_margin:.1f}%. FCFF margin is a separate forecast input.',
                    f'{year}년 매출 대비 투자지출 후 영업현금흐름은 {cash_margin:.1f}%입니다. FCFF 마진은 별도로 입력합니다.',
                ))
                st.link_button(bi('Historical financial statements', '과거 재무제표 원문'), facts['source'])
            growth_column, margin_column, wacc_column = st.columns(3)
            growth = rate_input(growth_column, bi('Existing business sales growth (%)', '기존 사업 매출 성장률 (%)'),
                                f'valuation_growth_{ticker}', 5.0, -40.0, 50.0)
            margin = rate_input(margin_column, bi('FCFF margin (%)', 'FCFF 마진 (%)'),
                                f'valuation_margin_{ticker}', 20.0, 0.0, 90.0)
            wacc = rate_input(wacc_column, 'WACC (%)', f'valuation_wacc_{ticker}', 9.0, 1.0, 30.0)
            if wacc > terminal_growth:
                assumptions[ticker] = (growth, margin, wacc)
            else:
                st.warning(bi(f'WACC for {ticker} must exceed terminal growth.',
                              f'{ticker}의 WACC는 영구성장률보다 높아야 합니다.'))

    invalid_tickers = ', '.join(ticker for ticker in eligible if ticker not in assumptions)
    if invalid_tickers:
        st.warning(bi(f'Update WACC or terminal growth to value {invalid_tickers}.',
                      f'{invalid_tickers}의 가치를 평가하려면 WACC 또는 영구성장률을 수정하세요.'))
    if not assumptions:
        return []

    annual_rows = []
    summaries = []
    for ticker, (growth, margin, wacc) in assumptions.items():
        revenue = company_totals[ticker]
        scenario_rates = {
            'downside': (growth - 0.03, max(0.0, margin - 0.03), wacc + 0.02),
            'base': (growth, margin, wacc),
            'upside': (growth + 0.03, margin + 0.03, wacc),
        }
        stress = (stress_inputs or {}).get(ticker)
        facts = (financial_facts or {}).get(ticker, {})
        if stress is not None:
            scenario_rates['stress'] = scenario_rates['base']

        values = {}
        pipeline = (pipeline_inputs or {}).get(ticker)
        for scenario, rates in scenario_rates.items():
            rows = project_scenario(ticker, year, revenue, years, scenario, (*rates, terminal_growth),
                                    pipeline, stress if scenario == 'stress' else None,
                                    (stress or {}).get('debt_schedule'))
            for row in rows:
                row.update(valuation_date=facts.get('period_end'), revenue_source=facts.get('source'))
            annual_rows.extend(rows)
            values[scenario] = rows[-1]['enterprise_value']
            if scenario == 'base':
                terminal_pv = rows[-1]['discounted_terminal_value']

        base = values['base']
        summaries.append({
            'ticker': ticker, 'revenue': revenue,
            'downside': values['downside'], 'base': base, 'upside': values['upside'],
            'multiple': base / revenue,
            'terminal_share': 100 * terminal_pv / base if base else None,
            'downside_loss': 100 * (base - values['downside']) / base if base else None,
        })

    _valuation_table(summaries)
    _annual_view(annual_rows, year)
    _sensitivity_view(annual_rows, list(assumptions))
    with st.expander(bi('Calculation and assumptions', '계산 방식과 가정')):
        st.markdown(bi(
            'FCFF equals projected company sales times the FCFF margin. EV adds the present value of annual FCFF '
            'and a growing perpetuity based on the final forecast year’s FCFF, WACC and terminal growth. '
            'The final forecast year establishes the terminal sales mix and recurring shocks. The model uses '
            'price and exclusivity changes within the explicit forecast horizon. Debt repayments inform '
            'coverage and stay outside FCFF. EV/sales uses reported sales for the selected fiscal year.',
            '기업 잉여현금흐름(FCFF)은 예상 매출에 FCFF 마진을 곱해 구합니다. 기업가치(EV)는 연간 FCFF의 현재가치와 '
            '마지막 예측 연도 FCFF, WACC, 영구성장률로 계산한 계속가치의 현재가치를 더한 값입니다. '
            '계속가치에는 마지막 예측 연도의 매출 구성과 지속되는 충격을 적용합니다. '
            '약가와 독점권 변동은 예측 기간 내에 반영합니다. 부채 상환액은 상환여력 계산에 사용합니다. '
            '기업가치 / 매출은 선택한 회계연도의 공시 매출을 분모로 사용합니다.',
        ))
        st.markdown(bi(
            'Downside reduces sales growth and FCFF margin by 3 percentage points each and raises WACC by 2 points. '
            'Upside raises growth and margin by 3 points. The FCFF margin floor is zero. '
            'Any included pipeline uses probability-weighted incremental sales, modeled at one-third, two-thirds, '
            'and then all of the mature amount starting in the launch year. Programs launching after the forecast '
            'horizon contribute zero. The same initial pipeline inputs apply to each scenario.',
            '하방은 매출 성장률과 FCFF 마진을 각각 3%p 낮추고 WACC를 2%p 높입니다. 상방은 성장률과 마진을 3%p 높입니다. '
            'FCFF 마진의 하한은 0%입니다. 파이프라인 증분 매출은 성공확률로 가중하고, 출시 첫해부터 성숙기 매출의 '
            '3분의 1, 3분의 2, 전액을 순서대로 적용합니다. 예측 기간 후에 출시되는 파이프라인의 기여액은 0입니다. '
            '파이프라인의 초기 가정은 시나리오별로 동일하게 적용합니다.',
        ))
    return annual_rows
