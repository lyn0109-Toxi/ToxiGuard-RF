"""Shared artwork and data summaries for the Streamlit workspaces."""
import base64
import html
from functools import lru_cache
from pathlib import Path

import streamlit as st

from chart_theme import company_color
from rf_i18n import bi

ASSETS = Path(__file__).parent / 'assets'


@lru_cache(maxsize=2)
def _image_url(filename, mime_type):
    data = base64.b64encode((ASSETS / filename).read_bytes()).decode('ascii')
    return f'data:{mime_type};base64,{data}'


def render_shell(motion):
    st.html(ASSETS / 'workspace.css')
    icon = _image_url('toxiguard-icon.png', 'image/png')
    preference = '' if motion else ' tg-brand--no-motion'
    st.html(f'<div class="tg-brand{preference}"><img src="{icon}" alt="">ToxiGuard-RF</div>')


def render_hero(title, description=''):
    photo = _image_url('biopharma-hero.webp', 'image/webp')
    copy = f'<p>{html.escape(description)}</p>' if description else ''
    st.html(
        '<section class="nora-hero">'
        '<div class="tg-hero-art" aria-hidden="true">'
        f'<img class="tg-hero-image" src="{photo}" alt="">'
        '<span class="tg-hero-grid"></span><span class="tg-hero-scan"></span></div>'
        f'<div class="tg-hero-copy"><h1>{html.escape(title)}</h1>{copy}</div></section>'
    )


def _spark_bars(history, row):
    basis = history.loc[
        history.ticker.eq(row.ticker) & history.currency.eq(row.currency)
        & history.fiscal_year.between(row.fiscal_year - 4, row.fiscal_year)
    ].sort_values('fiscal_year')
    years = basis.fiscal_year.tolist()
    values = basis.revenue_billions.tolist()
    if (
        len(years) < 2 or years != list(range(years[0], row.fiscal_year + 1))
        or min(values) < 0 or max(values) <= 0
        or basis[['taxonomy', 'concept']].drop_duplicates().shape[0] != 1
    ):
        return ''

    unit = bi(f'{row.currency} billion', f'{row.currency} 십억')
    points = '; '.join(f'{year} · {value:,.3f} {unit}' for year, value in zip(years, values))
    bars = ''.join(
        f'<i style="--spark-height:{value / max(values):.2%};--item:{index}"></i>'
        for index, value in enumerate(values)
    )
    return f'<div class="tg-spark" role="img" aria-label="{html.escape(points)}" title="{html.escape(points)}">{bars}</div>'


def _card(label, value, detail, *, accent='#086F65', graphic=''):
    return (
        f'<section class="tg-signal-card" style="--signal:{accent}">'
        f'<div class="tg-signal-copy"><p>{html.escape(label)}</p>'
        f'<strong>{html.escape(value)}</strong><small>{html.escape(detail)}</small></div>'
        f'{graphic}</section>'
    )


def render_company_summary(annual, history, selected_count):
    coverage = annual.ticker.nunique()
    currencies = ' · '.join(sorted(annual.currency.unique()))
    graphic = (
        '<div class="tg-coverage" aria-hidden="true">'
        f'<i style="--coverage:{coverage / selected_count:.2%}"></i></div>'
    ) if selected_count else ''
    coverage_card = _card(
        bi('Companies with data', '자료 보유 회사'), f'{coverage} / {selected_count}',
        bi(f'Reporting currency · {currencies}', f'공시 통화 · {currencies}'), graphic=graphic,
    )

    if annual.currency.nunique() == 1:
        lead = annual.loc[annual.revenue.idxmax()]
        leaders = ' · '.join(sorted(set(annual.loc[annual.revenue.eq(lead.revenue), 'ticker'])))
        revenue_card = _card(
            bi('Highest reported revenue', '최대 공시 매출'), f'{lead.revenue_billions:,.2f}',
            bi(f'{leaders} · {lead.currency} billion', f'{leaders} · {lead.currency} 십억'),
            accent=company_color(lead.ticker),
            graphic=_spark_bars(history, lead) if leaders == lead.ticker else '',
        )
    else:
        revenue_card = _card(
            bi('Reporting currencies', '공시 통화'), currencies,
            bi('Revenue shown by currency', '통화별 매출 비교'),
        )

    growth = annual.dropna(subset=['yoy_pct'])
    if growth.empty:
        growth_card = _card(bi('Highest YoY growth', '최고 전년 대비 성장률'), '—',
                            bi('Comparable prior period unavailable', '비교 가능한 직전 연도 없음'))
    else:
        lead = growth.loc[growth.yoy_pct.idxmax()]
        leaders = ' · '.join(sorted(set(growth.loc[growth.yoy_pct.eq(lead.yoy_pct), 'ticker'])))
        growth_card = _card(bi('Highest YoY growth', '최고 전년 대비 성장률'),
                            f'{lead.yoy_pct:+.1f}%', leaders, accent=company_color(lead.ticker))
    st.html(f'<div class="tg-summary">{coverage_card}{revenue_card}{growth_card}</div>')
