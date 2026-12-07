"""Annual comparison of country and region revenue reported by issuers."""
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from chart_theme import CHART_CONFIG, apply_chart_style, company_color, company_marker
from rf_i18n import bi

SNAPSHOT = Path(__file__).parent / 'data' / 'geographic_revenue_snapshot.json'


def reported_markets(company):
    international = company['international_total']
    return [
        *company['markets'],
        {
            **international, 'name_en': 'Outside the United States',
            'name_ko': '미국 외 전체', 'kind': 'region',
        },
    ]


def _history_chart(frame, selected_year):
    years = list(range(int(frame['fiscal_year'].min()), int(frame['fiscal_year'].max()) + 1))
    unit = bi('USD billion', '십억 달러')
    change_label = bi('YoY change', '전년 대비 증감액')
    growth_label = bi('YoY growth', '전년 대비 성장률')
    fig = go.Figure()
    for ticker, company in frame.groupby('company', sort=False):
        values = company.set_index('fiscal_year').reindex(years)
        notes = []
        for row in values.itertuples():
            note = ''
            if pd.notna(row.change_usd_bn):
                note += f'<br>{change_label} · {row.change_usd_bn:+,.3f} {unit}'
            if pd.notna(row.yoy_pct):
                note += f'<br>{growth_label} · {row.yoy_pct:+,.1f}%'
            notes.append(note)
        color = company_color(ticker)
        fig.add_scatter(
            x=years, y=values['revenue_usd_bn'], name=ticker, mode='lines+markers', connectgaps=False,
            line=dict(color=color, width=2.5),
            marker=dict(
                color=color, symbol=company_marker(ticker), line=dict(color='white', width=1),
                size=[12 if year == selected_year else 8 for year in years],
            ),
            customdata=notes,
            hovertemplate=f'<b>{ticker}</b> · %{{x}}<br>%{{y:,.3f}} {unit}%{{customdata}}<extra></extra>',
        )
    apply_chart_style(fig, height=330)
    selected = frame[frame['fiscal_year'] == selected_year].sort_values('revenue_usd_bn')
    if not selected.empty:
        fig.add_vrect(
            x0=selected_year - 0.10, x1=selected_year + 0.12,
            fillcolor='#DDEDF3', opacity=0.75, layer='below', line_width=0,
        )
        center = (len(selected) - 1) / 2
        for index, row in enumerate(selected.itertuples()):
            fig.add_annotation(
                x=selected_year, y=row.revenue_usd_bn,
                text=f'<b>{row.company}</b> · {row.revenue_usd_bn:,.3f}',
                showarrow=False, xanchor='right', xshift=-10, yshift=16 * (index - center),
                bgcolor='rgba(255,255,255,0.88)', borderpad=2,
                font=dict(size=11, color=company_color(row.company)),
            )
    fig.update_xaxes(
        title_text=bi('Fiscal year', '회계연도'), tickmode='array', tickvals=years, tickformat='d',
        ticktext=[f'<b>{year}</b>' if year == selected_year else str(year) for year in years],
        range=[years[0] - 0.15, years[-1] + 0.15], showgrid=False,
    )
    fig.update_yaxes(title_text=unit, tickformat=',~g', nticks=5, rangemode='tozero', zeroline=True)
    return fig


def render(tickers, year):
    st.subheader(bi('Revenue by country and region', '국가·지역별 매출과 성장'))
    snapshot = json.loads(SNAPSHOT.read_text(encoding='utf-8'))['companies']
    available = {ticker: snapshot[ticker] for ticker in tickers if ticker in snapshot}
    if not available:
        st.info(bi('There is no geographic snapshot for the selected companies.', '선택한 회사의 국가·지역 공시 저장 자료가 없습니다.'))
        return

    market_labels = {
        market['name_en']: bi(market['name_en'], market['name_ko'])
        for company in available.values() for market in reported_markets(company)
    }
    market_types = {
        market['name_en']: market['kind']
        for company in available.values() for market in reported_markets(company)
    }
    countries = sorted(name for name, kind in market_types.items() if kind == 'country')
    regions = sorted(name for name, kind in market_types.items() if kind == 'region')
    options = countries + regions
    if 'United States' in options:
        options.remove('United States')
        options.insert(0, 'United States')
    market_name = st.selectbox(bi('Reported market', '공시 시장'), options,
                               format_func=market_labels.__getitem__, key='geography_market')
    scope_label = bi('Country', '국가') if market_types[market_name] == 'country' else bi('Region', '지역')
    st.caption(bi(
        f'{scope_label} · USD billions. Attribution follows each company’s filing. Regional boundaries and attribution can differ by issuer.',
        f'{scope_label} · 십억 달러. 매출 귀속 기준은 각 회사 공시를 따릅니다. 지역 범위와 귀속 기준은 회사별로 다를 수 있습니다.',
    ))

    history = []
    for ticker, company in available.items():
        market = next((row for row in reported_markets(company) if row['name_en'] == market_name), None)
        if market is None:
            continue
        for period, amount in market['amounts'].items():
            if amount is None or int(period) > year:
                continue
            prior = market['amounts'].get(str(int(period) - 1))
            history.append({
                'company': ticker, 'market': market_name, 'fiscal_year': int(period),
                'currency': company['currency'], 'revenue_usd_bn': amount / 1000,
                'change_usd_bn': (amount - prior) / 1000 if prior is not None else None,
                'yoy_pct': (amount - prior) / prior * 100 if prior else None,
                'attribution': bi(company['scope_en'], company['scope_ko']),
                'source': market.get('source_url', company['source_url']),
            })
    current = [row for row in history if row['fiscal_year'] == year]
    missing = ', '.join(ticker for ticker in tickers if not any(row['company'] == ticker for row in current))
    if missing:
        st.info(bi(f'No disclosed FY{year} amount for this market in the snapshot · {missing}',
                   f'이 시장의 {year}년 공시 금액 자료 없음 · {missing}'))
    if not history:
        return

    frame = pd.DataFrame(history).sort_values(['fiscal_year', 'company'])
    st.plotly_chart(_history_chart(frame, year), width='stretch', config=CHART_CONFIG)
    if current:
        fields = {
            'company': bi('Company', '회사'), 'revenue_usd_bn': bi('Revenue (USD bn)', '매출 (십억 달러)'),
            'change_usd_bn': bi('YoY change (USD bn)', '전년 대비 증감액 (십억 달러)'),
            'yoy_pct': bi('YoY growth', '전년 대비 성장률'),
            'attribution': bi('Reporting basis', '공시 기준'), 'source': bi('Original filing', '공시 원문'),
        }
        st.dataframe(pd.DataFrame(current)[list(fields)].rename(columns=fields), hide_index=True, width='stretch',
                     column_config={fields['revenue_usd_bn']: st.column_config.NumberColumn(format='%.3f'),
                                    fields['change_usd_bn']: st.column_config.NumberColumn(format='%+.3f'),
                                    fields['yoy_pct']: st.column_config.NumberColumn(format='%+.1f%%'),
                                    fields['source']: st.column_config.LinkColumn(display_text=bi('Open', '열기'))})
    st.download_button(bi('Download market history (CSV)', '시장별 추이 다운로드 (CSV)'),
                       frame.to_csv(index=False).encode('utf-8-sig'), file_name='toxiguard-geographic-revenue.csv',
                       mime='text/csv')
