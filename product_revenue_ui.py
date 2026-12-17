"""Compare selected, reported product lines in a common currency."""
import json
from math import fsum
from pathlib import Path
from textwrap import wrap

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from chart_theme import CHART_CONFIG, apply_chart_style, company_color
from financial_statements_ui import SNAPSHOT as FINANCIAL_SNAPSHOT
from geographic_revenue_ui import SNAPSHOT as GEOGRAPHIC_SNAPSHOT, reported_markets
from rf_i18n import bi

SNAPSHOT = Path(__file__).parent / 'data' / 'product_revenue_snapshot.json'


def _company_revenue_series(market):
    """Return USD million revenue series and their sources for the same market."""
    if market == 'world':
        filings = json.loads(FINANCIAL_SNAPSHOT.read_text(encoding='utf-8'))
        return {
            ticker: (dict(zip(filings['years'], values['revenue'])), values['source'])
            for ticker, values in filings['companies'].items()
        }
    filings = json.loads(GEOGRAPHIC_SNAPSHOT.read_text(encoding='utf-8'))
    market_name = 'United States' if market == 'us' else 'Outside the United States'
    return {
        ticker: (
            {int(year): amount for year, amount in region['amounts'].items()},
            region.get('source_url', values['source_url']),
        )
        for ticker, values in filings['companies'].items()
        if values['currency'] == 'USD'
        for region in reported_markets(values) if region['name_en'] == market_name
    }


def _cagr_start_year(amounts, year):
    if (amounts.get(year) or 0) <= 0:
        return None
    start = year
    while (amounts.get(start - 1) or 0) > 0:
        start -= 1
    return start if start < year else None


def product_comparison(tickers, year, company_totals, market='world'):
    snapshot = json.loads(SNAPSHOT.read_text(encoding='utf-8'))
    years = snapshot['years']
    if year not in years:
        return []
    benchmark_series = _company_revenue_series(market)
    records = []
    for ticker in tickers:
        company = snapshot['companies'].get(ticker)
        if company is None:
            continue
        total = company_totals.get(ticker)
        company_amounts, company_source = benchmark_series.get(ticker, ({}, None))
        company_current = company_amounts.get(year)
        company_prior = company_amounts.get(year - 1)
        company_change = (company_current - company_prior) / 1000 if (
            company_current is not None and company_prior is not None
        ) else None
        sources = company['sources']
        for product, details in company['products'].items():
            amounts = dict(zip(years, details[market]))
            current = amounts.get(year)
            if current is None:
                continue
            prior = amounts.get(year - 1)
            change = round(current - prior, 1) if prior is not None else None
            cagr_start = _cagr_start_year(amounts, year)
            cagr_base = amounts[cagr_start] if cagr_start is not None else None
            cagr = ((current / cagr_base) ** (1 / (year - cagr_start)) - 1) * 100 if cagr_base else None
            source_key = details.get('world_source', 'current') if market == 'world' else 'regional'
            prior_key = 'prior' if market == 'world' else 'regional_prior'
            source = sources[source_key]
            historical_source = sources.get(prior_key, source)
            prior_source_through = company.get('prior_source_through', 0)
            records.append({
                'ticker': ticker,
                'product': product,
                'revenue': current / 1000,
                'prior_revenue': prior / 1000 if prior is not None else None,
                'share': current / (total * 1000) * 100 if market == 'world' and total else None,
                'change': change / 1000 if change is not None else None,
                'growth': change / prior * 100 if prior is not None and prior > 0 else None,
                'cagr': cagr,
                'cagr_start_year': cagr_start,
                'cagr_base_revenue': cagr_base / 1000 if cagr_base else None,
                'company_revenue': company_current / 1000 if company_current is not None else None,
                'company_prior_revenue': company_prior / 1000 if company_prior is not None else None,
                'company_change': company_change,
                'growth_contribution': change / company_prior * 100 if (
                    change is not None and company_change is not None and company_prior > 0
                ) else None,
                'source': historical_source if year <= prior_source_through else source,
                'prior_source': (historical_source if year - 1 <= prior_source_through else source)
                if prior is not None else None,
                'cagr_base_source': (historical_source if cagr_start <= prior_source_through else source)
                if cagr_start is not None else None,
                'company_source': company_source,
                'scope_en': details.get('scope_en', ''),
                'scope_ko': details.get('scope_ko', ''),
            })
    return sorted(records, key=lambda row: (-row['revenue'], row['ticker'], row['product']))


def _growth_evidence_frame(frame, year):
    """Present the existing values and sources without filling missing data."""
    labels = {
        'ticker': bi('Company', '회사'), 'product': bi('Product', '품목'),
        'current_year': bi('Comparison fiscal year', '비교 회계연도'),
        'revenue': bi('Current revenue (USD bn)', '비교 연도 매출 (십억 달러)'),
        'source': bi('Current source', '비교 연도 출처'),
        'prior_year': bi('Prior fiscal year', '전년 회계연도'),
        'prior_revenue': bi('Prior revenue (USD bn)', '전년 매출 (십억 달러)'),
        'prior_source': bi('Prior source', '전년 출처'),
        'cagr_start_year': bi('CAGR starting fiscal year', 'CAGR 시작 회계연도'),
        'cagr_base_revenue': bi('CAGR starting revenue (USD bn)', 'CAGR 시작 연도 매출 (십억 달러)'),
        'cagr_base_source': bi('CAGR starting source', 'CAGR 시작 연도 출처'),
    }
    values = frame.copy()
    values['current_year'] = year
    values['prior_year'] = year - 1
    values['cagr_start_year'] = pd.array(values['cagr_start_year'], dtype='Int64')
    return values[list(labels)].rename(columns=labels)


def _ranking_chart(plot, metric, metric_label):
    unit, precision, suffix = {
        'revenue': (bi('USD billions', '십억 달러'), ',.3f', ''),
        'change': (bi('USD billions', '십억 달러'), '+,.3f', ''),
        'growth': ('%', '+,.1f', '%'),
        'cagr': ('%', '+,.1f', '%'),
        'growth_contribution': (bi('Percentage points', '퍼센트포인트'), '+,.2f', bi(' pp', '%p')),
    }[metric]
    hover_unit = f' {unit}' if not suffix else ''
    fig = go.Figure()
    for ticker, rows in plot.groupby('ticker', sort=False):
        notes = [''] * len(rows)
        if metric == 'cagr':
            period_label = bi('CAGR period', 'CAGR 기간')
            notes = [f'<br>{period_label} · {period}' for period in rows['cagr_period']]
        elif metric == 'growth_contribution':
            change_label = bi('Product change', '품목 매출 증감')
            company_label = bi('Company change', '회사 매출 증감')
            dollars = bi('USD bn', '십억 달러')
            notes = [
                f'<br>{change_label} {product:+,.3f} {dollars}'
                f'<br>{company_label} {company:+,.3f} {dollars}'
                for product, company in zip(rows['change'], rows['company_change'])
            ]
        fig.add_bar(
            x=rows[metric], y=rows['label'], orientation='h', name=ticker,
            marker_color=company_color(ticker),
            text=[f'{value:{precision}}{suffix}' for value in rows[metric]],
            textposition='outside', textfont_size=11, cliponaxis=False, customdata=notes,
            hovertemplate=f'<b>%{{y}}</b><br>{metric_label} · %{{text}}{hover_unit}%{{customdata}}<extra></extra>',
        )
    display_labels = plot['label'].tolist()
    low = min(0, plot[metric].min())
    high = max(0, plot[metric].max())
    padding = (high - low or 1) * 0.25
    apply_chart_style(fig, height=max(280, 32 * len(plot) + 75))
    fig.update_layout(showlegend=False, barmode='overlay', bargap=0.29)
    fig.update_yaxes(
        categoryorder='array', categoryarray=display_labels, autorange='reversed',
        tickmode='array', tickvals=display_labels, ticktext=['<br>'.join(wrap(label, 23)) for label in display_labels],
        title_text=None, automargin=True, showgrid=False, tickfont_size=11,
    )
    fig.update_xaxes(
        title_text=unit, range=[low - padding if low < 0 else 0, high + padding],
        ticksuffix=suffix, tickformat=',~g', nticks=5, showgrid=True, zeroline=True, zerolinewidth=1.5,
    )
    return fig


def _revenue_mix_chart(frame):
    """Map each company to its consolidated total and the displayed product lines."""
    nodes = []
    unavailable = []
    other = bi('Other consolidated revenue', '나머지 연결 매출')
    consolidated = bi('Consolidated revenue', '연결 매출')
    unit = bi('USD bn', '십억 달러')
    for ticker, rows in frame.groupby('ticker', sort=True):
        total = rows['company_revenue'].iloc[0]
        shown = fsum(rows['revenue'])
        if pd.isna(total) or total <= 0 or shown <= 0 or shown > total or rows['revenue'].lt(0).any():
            unavailable.append(ticker)
            continue

        color = company_color(ticker)
        nodes.append(dict(
            id=ticker, parent='', label=ticker, value=total, text=f'{total:,.3f} {unit}', hover=consolidated, color=color,
        ))
        for row in rows[rows['revenue'] > 0].itertuples():
            share = f'{row.revenue / total:.1%}'
            nodes.append(dict(
                id=f'{ticker}:{row.product}', parent=ticker, label=row.product, value=row.revenue,
                text=share, hover=f'{ticker} · {share}', color=color,
            ))
        remainder = total - shown
        if remainder > 0:
            share = f'{remainder / total:.1%}'
            nodes.append(dict(
                id=f'{ticker}:remainder', parent=ticker, label=other, value=remainder,
                text=share, hover=f'{ticker} · {share}', color='#506671',
            ))
    if not nodes:
        return None, unavailable

    chart = pd.DataFrame(nodes)
    fig = go.Figure(go.Treemap(
        ids=chart['id'], parents=chart['parent'], labels=chart['label'], values=chart['value'],
        branchvalues='total', text=chart['text'], textinfo='label+text',
        textfont=dict(size=14, color='white'), marker=dict(colors=chart['color'], line=dict(color='white', width=2)),
        customdata=chart['hover'],
        hovertemplate=f'<b>%{{label}}</b><br>%{{value:,.3f}} {unit}<br>%{{customdata}}<extra></extra>',
    ))
    apply_chart_style(fig, height=390)
    fig.update_layout(margin=dict(l=6, r=6, t=12, b=6), uniformtext=dict(minsize=10, mode='hide'))
    return fig, unavailable


def render(tickers, year, company_totals, *, product_keys=None, key_prefix='product'):
    st.subheader(bi('Major product revenue and growth', '주요 품목 매출과 성장성'))
    markets = {
        'world': bi('Worldwide', '전 세계'),
        'us': bi('United States', '미국'),
        'international': bi('Outside the United States', '미국 외 전체'),
    }
    market = st.radio(bi('Product sales geography', '제품 매출 지역'), list(markets), horizontal=True,
                      format_func=markets.__getitem__, key=f'{key_prefix}_market')
    records = product_comparison(tickers, year, company_totals, market)
    if product_keys is not None:
        records = [row for row in records if (row['ticker'], row['product']) in product_keys]
        if not records:
            st.info(bi('No matched sales were reported for this year and market.',
                       '선택한 회계연도·지역의 연결된 품목 매출 자료가 없습니다.'))
        else:
            matched = {(row['ticker'], row['product']) for row in records}
            unavailable = ', '.join(f'{ticker} · {product}' for ticker, product in sorted(product_keys - matched))
            if unavailable:
                st.info(bi(f'No sales amount for this year and market · {unavailable}',
                           f'선택한 회계연도·지역의 매출 금액 없음 · {unavailable}'))
    else:
        covered = {row['ticker'] for row in records}
        missing = ', '.join(ticker for ticker in tickers if ticker not in covered)
        if missing:
            st.info(bi(f'No product snapshot for FY{year}: {missing}', f'{year}년 품목 저장 자료 없음 · {missing}'))
    if not records:
        return

    st.caption(bi(
        'SEC-filed revenue for selected product lines, fiscal 2023–2025, in USD billions. Growth requires a positive prior-year amount in the same geography. Lines can include grouped brands or collaboration revenue. Rounding may affect regional totals.',
        'SEC 공시에서 확인한 2023–2025년 주요 품목 매출입니다. 단위는 십억 달러이며, 같은 지역의 전년 매출이 양수일 때 성장률을 계산합니다. 일부 항목에는 제품군 또는 협업 매출이 포함되며, 반올림으로 지역 합계에 차이가 날 수 있습니다.',
    ))
    st.caption(bi(
        'CAGR uses the consecutive years with positive sales through the selected year. Growth contribution equals the product’s year-over-year change divided by prior-year consolidated revenue in the same market, in percentage points. Products shown cover only selected lines.',
        'CAGR은 선택한 연도까지 매출이 양수인 연속 기간으로 계산합니다. 성장 기여도는 품목의 전년 대비 매출 증감액을 같은 지역의 전년 연결 매출로 나눈 값이며, 단위는 %p입니다. 표에는 공시 품목 중 일부만 표시합니다.',
    ))
    frame = pd.DataFrame(records)
    frame['label'] = frame['product'] + ' · ' + frame['ticker']
    frame['cagr_period'] = [
        f'{row["cagr_start_year"]}–{year}' if row['cagr_start_year'] is not None else ''
        for row in records
    ]
    metrics = {
        'revenue': bi('Revenue', '매출'),
        'change': bi('Year-over-year change', '전년 대비 증감액'),
        'growth': bi('Year-over-year growth', '전년 대비 성장률'),
        'cagr': bi('Compound annual growth', '연복합 성장률'),
        'growth_contribution': bi('Contribution to company growth', '회사 성장 기여도'),
        'mix': bi('Revenue mix', '매출 구성'),
    }
    metric = st.radio(bi('Chart metric', '그래프 지표'), list(metrics), horizontal=True,
                      format_func=metrics.__getitem__, key=f'{key_prefix}_chart_metric')
    if metric == 'mix':
        fig, unavailable = _revenue_mix_chart(frame)
        if unavailable:
            tickers_without_mix = ', '.join(unavailable)
            st.info(bi(
                f'No revenue mix · {tickers_without_mix}. Mix requires non-negative displayed sales and a sum within the corresponding consolidated total.',
                f'매출 구성 자료 없음 · {tickers_without_mix}. 표시 품목이 모두 0 이상이고 그 합계가 같은 기간·지역의 연결 매출 이하여야 합니다.',
            ))
        if fig is not None:
            st.caption(bi(
                f'FY{year} · {markets[market]} · Tile area shows revenue. Percentages are shares of each company’s consolidated revenue. Gray represents the balance after the displayed lines.',
                f'{year} 회계연도 · {markets[market]} · 타일 면적은 매출액, 백분율은 각 회사의 연결 매출 비중입니다. 회색은 표시 품목을 뺀 나머지입니다.',
            ))
            st.plotly_chart(fig, width='stretch', config=CHART_CONFIG)
    else:
        plot = frame.dropna(subset=[metric]).sort_values([metric, 'ticker', 'product'], ascending=[False, True, True])
        if plot.empty:
            st.info(bi('The selected metric has no comparable revenue history.', '선택한 지표를 계산할 수 있는 비교 매출 자료가 없습니다.'))
        else:
            st.caption(bi(
                f'FY{year} · {markets[market]} · {len(plot)} of {len(frame)} product lines with comparable data',
                f'{year} 회계연도 · {markets[market]} · 비교 가능 품목 {len(plot)}/{len(frame)}개',
            ))
            st.plotly_chart(_ranking_chart(plot, metric, metrics[metric]), width='stretch', config=CHART_CONFIG)

    frame['scope'] = frame[bi('scope_en', 'scope_ko')]
    labels = {
        'ticker': bi('Company', '회사'), 'product': bi('Product', '품목'),
        'revenue': bi('Revenue (USD bn)', '매출 (십억 달러)'),
        'share': bi('Share of company revenue', '회사 매출 비중'),
        'change': bi('YoY change (USD bn)', '전년 대비 증감액 (십억 달러)'),
        'growth': bi('YoY growth', '전년 대비 성장률'),
        'cagr': bi('CAGR', '연복합 성장률'),
        'cagr_period': bi('CAGR period', 'CAGR 기간'),
        'company_change': bi('Company YoY change (USD bn)', '회사 매출 전년 대비 증감액 (십억 달러)'),
        'growth_contribution': bi('Contribution to company growth (pp)', '회사 성장 기여도 (%p)'),
        'scope': bi('Reporting basis', '공시 범위'),
        'source': bi('Annual filing', '연차보고서'),
        'company_source': bi('Company revenue filing', '회사 매출 공시'),
    }
    columns = {
        labels['revenue']: st.column_config.NumberColumn(format='%.3f'),
        labels['change']: st.column_config.NumberColumn(format='%+.3f'),
        labels['growth']: st.column_config.NumberColumn(format='%+.1f%%'),
        labels['cagr']: st.column_config.NumberColumn(format='%+.1f%%'),
        labels['company_change']: st.column_config.NumberColumn(format='%+.3f'),
        labels['growth_contribution']: st.column_config.NumberColumn(format='%+.2f'),
        labels['source']: st.column_config.LinkColumn(display_text=bi('Open', '열기')),
        labels['company_source']: st.column_config.LinkColumn(display_text=bi('Open', '열기')),
    }
    if market == 'world':
        columns[labels['share']] = st.column_config.NumberColumn(format='%.1f%%')
    else:
        del labels['share']
    st.dataframe(frame[list(labels)].rename(columns=labels), hide_index=True, width='stretch', column_config=columns)
    with st.expander(bi('Growth calculation values and sources', '성장률 계산값과 출처')):
        st.caption(bi(
            f'Comparison FY{year}; prior year FY{year-1}. CAGR starts in the shown fiscal year and ends in FY{year}. '
            'Amounts are in USD billions for the selected geography. Blank values or sources are unavailable, not zero; '
            'amounts are displayed to three decimals. Open the filings to verify scope and original precision.',
            f'비교 회계연도 {year}년 · 전년 {year-1}년. CAGR은 표시된 시작 회계연도부터 {year}년까지입니다. '
            '금액은 선택한 지역의 십억 달러 단위입니다. 빈 값이나 출처는 미확인이며 0이 아닙니다. '
            '화면 금액은 소수점 셋째 자리로 표시합니다. 범위와 원래 정밀도는 공시에서 확인하세요.',
        ))
        evidence = _growth_evidence_frame(frame, year)
        money_labels = [bi('Current revenue (USD bn)', '비교 연도 매출 (십억 달러)'),
                        bi('Prior revenue (USD bn)', '전년 매출 (십억 달러)'),
                        bi('CAGR starting revenue (USD bn)', 'CAGR 시작 연도 매출 (십억 달러)')]
        source_labels = [bi('Current source', '비교 연도 출처'), bi('Prior source', '전년 출처'),
                         bi('CAGR starting source', 'CAGR 시작 연도 출처')]
        st.dataframe(evidence, hide_index=True, width='stretch', column_config={
            **{label: st.column_config.NumberColumn(format='%.3f') for label in money_labels},
            **{label: st.column_config.LinkColumn(display_text=bi('Open', '열기')) for label in source_labels},
        })
    exported = frame.drop(columns=['label', 'scope']).rename(columns={
        'revenue': 'revenue_usd_billions', 'prior_revenue': 'prior_revenue_usd_billions',
        'change': 'yoy_change_usd_billions',
        'growth': 'yoy_growth_pct', 'share': 'company_revenue_share_pct',
        'cagr': 'cagr_pct', 'cagr_base_revenue': 'cagr_base_revenue_usd_billions',
        'company_revenue': 'company_revenue_usd_billions', 'company_prior_revenue': 'company_prior_revenue_usd_billions',
        'company_change': 'company_yoy_change_usd_billions', 'growth_contribution': 'growth_contribution_pp',
    }).assign(fiscal_year=year, market=market, currency='USD')
    exported['cagr_start_year'] = exported['cagr_start_year'].astype('Int64')
    st.download_button(bi('Download product comparison (CSV)', '품목 비교 다운로드 (CSV)'),
                       exported.to_csv(index=False).encode('utf-8-sig'),
                       file_name=f'toxiguard-product-revenue-{market}-{year}.csv', mime='text/csv')
