"""Shared Plotly styling and stable visual encodings for ToxiGuard-RF."""
from zlib import crc32

COMPANY_COLORS = {'MRK': '#087966', 'LLY': '#7441A2', 'PFE': '#255CB1'}
COMPANY_MARKERS = {'MRK': 'circle', 'LLY': 'diamond', 'PFE': 'square'}
FALLBACK_COLORS = ('#996022', '#AA3558', '#2C6681', '#4C6776', '#5A651C')
SCENARIO_COLORS = {
    'downside': '#A64821',
    'base': '#255CB1',
    'upside': '#087966',
    'stress': '#AA3558',
}
CHART_CONFIG = {'displaylogo': False, 'responsive': True, 'scrollZoom': False}


def company_color(ticker):
    if ticker in COMPANY_COLORS:
        return COMPANY_COLORS[ticker]
    return FALLBACK_COLORS[crc32(ticker.encode('utf-8')) % len(FALLBACK_COLORS)]


def company_marker(ticker):
    return COMPANY_MARKERS.get(ticker, 'triangle-up')


def apply_chart_style(fig, *, height=360, hovermode='closest'):
    fig.update_layout(
        template='plotly_white',
        height=height,
        margin=dict(l=12, r=16, t=38, b=48),
        paper_bgcolor='white',
        plot_bgcolor='#FBFDFE',
        font=dict(family='Arial, Noto Sans KR, Malgun Gothic, sans-serif', size=13, color='#1A3446'),
        title=dict(x=0.015, xanchor='left', font=dict(size=16, color='#163244')),
        legend=dict(orientation='h', yanchor='top', y=-0.20, x=0, title_text='',
                    bgcolor='#F0F7FA', font=dict(size=12)),
        hovermode=hovermode,
        hoverlabel=dict(bgcolor='#163244', bordercolor='#163244', font=dict(color='white', size=13)),
    )
    axes = dict(
        automargin=True,
        gridcolor='#E2EAF0',
        zerolinecolor='#8298A6',
        zerolinewidth=1.3,
        tickfont=dict(size=12, color='#385263'),
        title_font=dict(size=13, color='#263F50'),
    )
    fig.update_xaxes(**axes)
    fig.update_yaxes(**axes)
    return fig
