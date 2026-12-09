"""Explore indication text similarity and linked, reported product revenue."""
import json
from math import hypot
from pathlib import Path

import pandas as pd
import streamlit as st

from indication_embedding import embed_indications
from product_revenue_ui import product_comparison
from rf_i18n import bi

CATALOG = Path(__file__).parent / 'data' / 'indication_map.json'
INDICATION_KEY = 'revenue_indication'
MAP_REVISION_KEY = 'revenue_indication_map_revision'
AREAS = {
    'oncology': ('Oncology', '종양학', '#9D3D69', 'circle'),
    'cardiometabolic': ('Cardiometabolic', '심혈관·대사', '#185FA0', 'diamond'),
    'infectious': ('Infectious diseases', '감염질환', '#087966', 'square'),
    'immunology': ('Immunology', '면역질환', '#A54B22', 'triangle-up'),
    'neurology': ('Neurology', '신경질환', '#7543A5', 'cross'),
}


def _select_map_point(chart_key, valid_ids):
    event = st.session_state.get(chart_key, {})
    points = event.get('selection', {}).get('pick', [])
    if len(points) != 1:
        return
    identifier = points[0].get('id')
    if isinstance(identifier, str) and identifier in valid_ids:
        st.session_state[INDICATION_KEY] = identifier


def _reset_map_selection():
    # A fresh widget clears the chart's last native selection on dropdown changes.
    st.session_state[MAP_REVISION_KEY] = st.session_state.get(MAP_REVISION_KEY, 0) + 1


def _display_positions(layout):
    """Separate crowded map markers while keeping the similarity output intact."""
    positions = {identifier: [point['x'], point['y']] for identifier, point in layout.items()}
    points = list(positions.values())
    extent = max(max(abs(x), abs(y)) for x, y in points)
    spacing = 0.19 * max(extent, 0.5)
    for _ in range(24):
        adjusted = False
        for index, first in enumerate(points):
            for second in points[index + 1:]:
                dx, dy = second[0] - first[0], second[1] - first[1]
                distance = hypot(dx, dy)
                if distance >= spacing - 1e-6:
                    continue
                unit_x, unit_y = (dx / distance, dy / distance) if distance else (1, 0)
                shift = (spacing - distance) / 2
                first[0] -= unit_x * shift
                first[1] -= unit_y * shift
                second[0] += unit_x * shift
                second[1] += unit_y * shift
                adjusted = True
        if not adjusted:
            break
    return positions


def _render_map(catalog, positions, labels, coverage, selected):
    area_names = {key: bi(en, ko) for key, (en, ko, _, _) in AREAS.items()}
    points = []
    for node in catalog:
        identifier = node['id']
        companies = coverage[identifier]
        x, y = positions[identifier]
        points.append({
            'id': identifier, 'x': x, 'y': y,
            'indication': labels[identifier], 'area': area_names[node['area']],
            'coverage': ', '.join(companies) if companies else bi('No linked sales', '연결 매출 없음'),
            'issuers': len(companies), 'selected': selected == identifier,
        })
    max_coordinate = max(max(abs(x), abs(y)) for x, y in positions.values())
    span = max(0.12, max_coordinate * 1.15)
    area_legend = {'title': None, 'orient': 'bottom', 'columns': 3, 'labelFontSize': 12}
    spec = {
        '$schema': 'https://vega.github.io/schema/vega-lite/v5.json',
        'description': bi('Selectable map of indication text similarity', '선택 가능한 적응증 텍스트 유사도 지도'),
        'usermeta': {'embedOptions': {'renderer': 'svg'}},
        'data': {'values': points},
        'height': 345,
        'padding': {'top': 10, 'right': 10, 'bottom': 10, 'left': 10},
        'mark': {'type': 'point', 'filled': True, 'cursor': 'pointer'},
        'params': [{'name': 'pick', 'select': {'type': 'point', 'fields': ['id'], 'toggle': False}}],
        'encoding': {
            'x': {'field': 'x', 'type': 'quantitative', 'axis': None, 'scale': {'domain': [-span, span]}},
            'y': {'field': 'y', 'type': 'quantitative', 'axis': None, 'scale': {'domain': [-span, span]}},
            'color': {
                'field': 'area', 'type': 'nominal', 'legend': area_legend,
                'scale': {'domain': list(area_names.values()), 'range': [area[2] for area in AREAS.values()]},
            },
            'shape': {
                'field': 'area', 'type': 'nominal', 'legend': area_legend,
                'scale': {'domain': list(area_names.values()), 'range': [area[3] for area in AREAS.values()]},
            },
            'size': {'field': 'issuers', 'type': 'quantitative', 'legend': None,
                     'scale': {'domain': [0, 3], 'range': [115, 370]}},
            'opacity': {'condition': {'test': 'datum.issuers > 0 || datum.selected', 'value': 0.96}, 'value': 0.34},
            'stroke': {'condition': {'test': 'datum.selected', 'value': '#143448'}, 'value': '#FFFFFF'},
            'strokeWidth': {'condition': {'test': 'datum.selected', 'value': 3}, 'value': 1.5},
            'tooltip': [
                {'field': 'indication', 'type': 'nominal', 'title': bi('Indication', '적응증')},
                {'field': 'area', 'type': 'nominal', 'title': bi('Therapeutic area', '치료 영역')},
                {'field': 'coverage', 'type': 'nominal', 'title': bi('Companies with linked sales', '매출 연결 회사')},
            ],
        },
        'config': {
            'background': '#FBFDFE', 'font': 'Arial, Noto Sans KR, sans-serif',
            'view': {'stroke': '#DFE9F0'}, 'legend': {'labelColor': '#1A3446'},
        },
    }
    chart_key = f"revenue_indication_map_{st.session_state.get(MAP_REVISION_KEY, 0)}"
    with st.container(horizontal=True, horizontal_alignment='center'):
        with st.container(width=415):
            st.vega_lite_chart(
                spec, key=chart_key, theme=None, width='stretch',
                selection_mode='pick', on_select=lambda: _select_map_point(chart_key, labels),
            )


def _render_products(records, node):
    links = {(link['ticker'], link['product']): link for link in node['products']}
    rows = []
    for record in records:
        link = links.get((record['ticker'], record['product']))
        if link is None:
            continue
        rows.append({
            'rank': len(rows) + 1,
            'ticker': record['ticker'], 'product': record['product'],
            'revenue': record['revenue'], 'growth': record['growth'],
            'indication_source': link['source_url'], 'revenue_source': record['source'],
            'prior_source': record.get('prior_source') if record['growth'] is not None else None,
            'note': bi(link['note_en'], link['note_ko']),
        })
    if not rows:
        st.info(bi('No linked product filing is available for this indication in the selected companies and year.',
                   '선택한 회사와 연도에 이 적응증과 연결된 품목 매출 공시가 없습니다.'))
        return

    labels = {
        'rank': bi('Rank', '순위'),
        'ticker': bi('Company', '회사'), 'product': bi('Product', '품목'),
        'revenue': bi('Full product revenue (USD bn)', '제품 전체 매출 (십억 달러)'),
        'growth': bi('Full product YoY', '제품 전체 매출 성장률'),
        'indication_source': bi('Indication source', '적응증 출처'),
        'revenue_source': bi('Revenue source', '매출 출처'),
        'prior_source': bi('Prior-year revenue source', '전년 매출 출처'),
        'note': bi('Disclosure scope', '공시 범위'),
    }
    st.dataframe(pd.DataFrame(rows).rename(columns=labels), hide_index=True, width='stretch',
                 column_config={
                     labels['revenue']: st.column_config.NumberColumn(format='%.3f'),
                     labels['growth']: st.column_config.NumberColumn(format='%+.1f%%'),
                     labels['indication_source']: st.column_config.LinkColumn(display_text=bi('Open', '열기')),
                     labels['revenue_source']: st.column_config.LinkColumn(display_text=bi('Open', '열기')),
                     labels['prior_source']: st.column_config.LinkColumn(display_text=bi('Open', '열기')),
                     labels['note']: st.column_config.TextColumn(width='large'),
                 })


def render(tickers, year):
    st.subheader(bi('Indication similarity map', '적응증 유사도 지도'))
    catalog = json.loads(CATALOG.read_text(encoding='utf-8'))
    if not catalog:
        st.info(bi('No indication records are available.', '표시할 적응증 자료가 없습니다.'))
        return

    nodes = {node['id']: node for node in catalog}
    labels = {identifier: bi(node['title_en'], node['title_ko']) for identifier, node in nodes.items()}
    layout = embed_indications(catalog)
    records = product_comparison(tickers, year, {})
    reported = {(row['ticker'], row['product']) for row in records}
    coverage = {
        identifier: sorted({link['ticker'] for link in node['products']
                            if (link['ticker'], link['product']) in reported})
        for identifier, node in nodes.items()
    }
    covered = sum(bool(companies) for companies in coverage.values())
    st.caption(bi(
        f'FY{year} · {covered} of {len(nodes)} indications link to reported product sales for the selected companies. '
        'Larger points link to more reporting companies. Faded points remain selectable.',
        f'{year}년 · 적응증 {len(nodes)}개 중 {covered}개에 선택한 회사의 공시 품목 매출이 연결됩니다. '
        '점이 클수록 연결된 회사가 많으며, 흐린 점도 선택할 수 있습니다.',
    ))
    if st.session_state.get(INDICATION_KEY) not in nodes:
        st.session_state[INDICATION_KEY] = next(
            (identifier for identifier, companies in coverage.items() if companies), next(iter(nodes))
        )
    map_container = st.container()
    selected = st.selectbox(
        bi('Indication', '적응증'), list(nodes), format_func=labels.__getitem__,
        key=INDICATION_KEY, on_change=_reset_map_selection,
    )
    with map_container:
        _render_map(catalog, _display_positions(layout), labels, coverage, selected)
        st.caption(bi('Select a point or use the list below.', '점을 선택하거나 아래 적응증 목록을 이용하세요.'))
        st.caption(bi(
            'Point positions use TF-IDF and cosine similarity of English indication descriptions, projected with '
            'classical MDS. Close points are spaced for easier selection. Neighbor ranks use the original cosine scores.',
            '영문 적응증 설명의 TF-IDF와 코사인 유사도를 고전적 다차원 척도법(MDS)으로 투영한 지도입니다. '
            '가까이 모인 점을 벌려 선택하기 쉽게 표시합니다. 유사도 순위는 원래의 코사인 점수를 사용합니다.',
        ))

    st.subheader(labels[selected])
    similar = [(other, score) for other, score in layout[selected]['neighbors'] if score >= 0.10][:3]
    st.caption(bi(
        'English description word similarity (TF-IDF cosine score, 0–1). Neighbors shown have a score of at least 0.10; '
        'at most three are listed, using the original scores. Verify the source text and product labels. '
        'This score is not clinical relevance, therapeutic equivalence, safety, approval, or a predicted probability.',
        '영문 설명의 단어 유사도(TF-IDF 코사인 점수, 0–1)입니다. 원래 점수가 0.10 이상인 항목을 최대 3개 표시합니다. '
        '원문과 제품 허가사항을 확인하세요. 이 점수는 임상적 관련성, 치료 동등성, 안전성, 허가 여부 또는 예측 확률이 아닙니다.',
    ))
    if similar:
        st.caption(bi('Closest descriptions (cosine score)', '가까운 설명 (코사인 점수)') + ' · ' +
                   ' · '.join(f'{labels[other]} ({score:.2f})' for other, score in similar))
    st.caption(bi(
        'Indication links are based on FY2025 filings. The selected fiscal-year sales cover the full product '
        'or product family, including any other uses. '
        'The filings do not allocate these amounts to individual indications. A product may appear in multiple filters.',
        '적응증 연결은 2025 회계연도 공시를 기준으로 합니다. 매출은 선택한 연도의 제품 또는 제품군 전체 공시 수치이며 다른 사용 목적도 포함합니다. '
        '개별 적응증에 배분된 매출은 공시되지 않았습니다. '
        '한 제품이 여러 적응증에 표시될 수 있습니다.',
    ))
    _render_products(records, nodes[selected])
