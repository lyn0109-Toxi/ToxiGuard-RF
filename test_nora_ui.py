"""Interaction regressions for company selection, bilingual state and sources."""
import copy
import unittest
from unittest.mock import patch

import requests
from streamlit.testing.v1 import AppTest

from nora_ui import load_snapshot


class NoraInteractionTests(unittest.TestCase):
    def app(self):
        app=AppTest.from_file('streamlit_app.py',default_timeout=15).run()
        self.assertEqual(list(app.exception),[])
        return app

    def test_default_is_company_comparison_with_real_source_rows(self):
        app=self.app()
        self.assertEqual(app.radio(key='nora_mode').value,'companies')
        self.assertEqual(app.radio(key='rf_lang').value,'ko')
        self.assertEqual(app.multiselect(key='nora_selected').value,['LLY','PFE','MRK'])
        self.assertEqual(app.selectbox(key='nora_year').value,2025)
        self.assertTrue(any('실시간 조회 결과가 아닙니다' in element.value for element in app.info))
        self.assertEqual(len(app.dataframe[1].value),9)

    def test_korean_search_add_remove_and_language_retains_selection(self):
        app=self.app()
        app.text_input(key='nora_query').set_value('다케다').run()
        self.assertEqual(app.selectbox(key='nora_candidate').value,'TAK')
        app.button(key='nora_add').click().run()
        self.assertIn('TAK',app.multiselect(key='nora_selected').value)
        self.assertTrue(any('TAK' in element.value for element in app.warning))
        app.radio(key='rf_lang').set_value('en').run()
        self.assertIn('TAK',app.multiselect(key='nora_selected').value)
        self.assertEqual(list(app.exception),[])
        app.multiselect(key='nora_selected').set_value(['PFE']).run()
        self.assertEqual(set(app.dataframe[1].value.Ticker),{'PFE'})

    def test_unsupported_search_does_not_change_company(self):
        app=self.app()
        app.text_input(key='nora_query').set_value('삼성바이오로직스').run()
        self.assertEqual(app.multiselect(key='nora_selected').value,['LLY','PFE','MRK'])
        self.assertTrue(any('DART' in element.value for element in app.info))
        self.assertEqual(list(app.exception),[])

    def test_no_selection_renders_empty_state(self):
        app=self.app()
        app.multiselect(key='nora_selected').set_value([]).run()
        self.assertTrue(app.button(key='nora_refresh').disabled)
        self.assertEqual(len(app.dataframe),0)
        self.assertEqual(list(app.exception),[])

    def test_failed_refresh_keeps_snapshot_with_visible_failure(self):
        app=self.app()
        original=copy.deepcopy(app.session_state.nora_records)
        response=requests.Response();response.status_code=403
        with patch('nora_ui.cached_fetch',side_effect=requests.HTTPError('Forbidden',response=response)) as fetch:
            app.button(key='nora_refresh').click().run()
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(app.session_state.nora_records,original)
        self.assertEqual(len(app.warning),1)
        self.assertIn('403', app.warning[0].value)
        self.assertIn('남은 요청을 중단했습니다 · PFE, MRK', app.warning[0].value)
        self.assertTrue(any('실시간 조회 결과가 아닙니다' in message.value for message in app.info))
        self.assertEqual(list(app.exception),[])

    def test_jnj_saved_sales_remain_available_after_denied_refresh(self):
        app = self.app()
        app.multiselect(key='nora_selected').set_value(['LLY', 'PFE', 'MRK', 'JNJ']).run()
        response = requests.Response()
        response.status_code = 403
        with patch('nora_ui.cached_fetch', side_effect=requests.HTTPError('Forbidden', response=response)):
            app.button(key='nora_refresh').click().run()

        comparison = app.dataframe[0].value.set_index('티커')
        self.assertEqual(set(comparison.index), {'LLY', 'PFE', 'MRK', 'JNJ'})
        self.assertEqual(comparison.loc['JNJ', '매출 (십억 단위)'], 94.193)
        self.assertAlmostEqual(comparison.loc['JNJ', '전년 대비 (%)'], (94193 / 88821 - 1) * 100)
        self.assertFalse(any('회계연도 자료 없음: JNJ' in item.value for item in app.warning))
        self.assertEqual(len([item for item in app.warning if '403' in item.value]), 1)
        timestamps = load_snapshot()['retrieved_at_by_ticker']
        self.assertEqual(app.session_state.nora_retrieved['JNJ'], timestamps['JNJ'])
        self.assertTrue(any(f'{timestamps["JNJ"][:10]} · JNJ' in item.value for item in app.info))
        self.assertFalse(app.exception)

    def test_successful_refresh_replaces_only_requested_company(self):
        app=self.app()
        app.multiselect(key='nora_selected').set_value(['PFE']).run()
        rows=[dict(row,source_kind='sec_companyfacts') for row in load_snapshot()['records'] if row['ticker']=='PFE']
        with patch('nora_ui.cached_fetch',return_value={'records':rows,'retrieved_at':'2026-09-28T12:00:00+00:00'}):
            app.button(key='nora_refresh').click().run()
        self.assertEqual(app.session_state.nora_records['PFE'],rows)
        self.assertTrue(app.session_state.nora_records['LLY'])
        self.assertFalse(app.session_state.nora_errors)
        self.assertEqual(app.session_state.nora_retrieved['PFE'],'2026-09-28T12:00:00+00:00')
        self.assertFalse(any('저장 자료' in message.value for message in app.info))
        self.assertEqual(list(app.exception),[])

    def test_proxy_failure_preserves_merck_snapshot_and_translates_warning(self):
        app = self.app()
        app.multiselect(key='nora_selected').set_value(['MRK']).run()
        original = copy.deepcopy(app.session_state.nora_records['MRK'])
        checked_at = app.session_state.nora_retrieved['MRK']
        proxy_error = requests.exceptions.ProxyError('Tunnel connection failed: 403 Forbidden')
        with patch('revenue_filing_tool.SecClient.company_facts', side_effect=proxy_error):
            app.button(key='nora_refresh').click().run()

        self.assertEqual(app.session_state.nora_records['MRK'], original)
        self.assertEqual(app.session_state.nora_retrieved['MRK'], checked_at)
        self.assertIn('프록시가 data.sec.gov에 연결하지 못했습니다', app.warning[0].value)
        self.assertIn('기존에 불러온 자료를 표시합니다', app.warning[0].value)
        app.radio(key='rf_lang').set_value('en').run()
        self.assertIn('deployment proxy could not connect to data.sec.gov', app.warning[0].value)
        self.assertIn('Previously loaded data remains visible', app.warning[0].value)
        self.assertEqual(list(app.exception), [])

    def test_workspace_switch_retains_company_data(self):
        app=self.app()
        app.multiselect(key='nora_selected').set_value(['PFE']).run()
        app.radio(key='nora_mode').set_value('forecast').run()
        self.assertEqual(list(app.exception),[])
        app.number_input(key='reported_sales').set_value(6789.0).run()
        app.radio(key='nora_mode').set_value('companies').run()
        self.assertEqual(list(app.exception),[])
        self.assertEqual(app.multiselect(key='nora_selected').value,['PFE'])
        app.radio(key='nora_mode').set_value('forecast').run()
        self.assertEqual(app.number_input(key='reported_sales').value,6789.0)

    def test_product_comparison_uses_selected_companies_and_fiscal_year(self):
        app = self.app()
        app.multiselect(key='nora_selected').set_value(['MRK', 'TAK']).run()
        app.selectbox(key='nora_year').set_value(2024).run()
        product_tab = next(tab for tab in app.tabs if tab.label == '주요 품목')
        products = product_tab.dataframe[0].value.set_index('품목')
        self.assertEqual(set(products['회사']), {'MRK'})
        self.assertEqual(products.loc['Keytruda', '매출 (십억 달러)'], 29.482)
        self.assertAlmostEqual(products.loc['Keytruda', '회사 매출 비중'], 29.482 / 64.168 * 100)
        self.assertAlmostEqual(products.loc['Keytruda', '전년 대비 성장률'], (29482 - 25011) / 25011 * 100)
        self.assertTrue(any('TAK' in item.value for item in product_tab.info))
        app.selectbox(key='nora_year').set_value(2023).run()
        product_tab = next(tab for tab in app.tabs if tab.label == '주요 품목')
        self.assertTrue(product_tab.dataframe[0].value['전년 대비 성장률'].isna().all())

    def test_market_without_a_reported_country_amount_remains_missing(self):
        app = self.app()
        app.selectbox(key='geography_market').set_value('China').run()
        geography = next(tab for tab in app.tabs if tab.label == '국가·지역')
        values = geography.dataframe[0].value.set_index('회사')
        self.assertEqual(set(values.index), {'LLY', 'MRK'})
        self.assertEqual(values.loc['MRK', '매출 (십억 달러)'], 1.939)
        self.assertTrue(any('PFE' in item.value for item in geography.info))
        app.selectbox(key='geography_market').set_value('United States').run()
        geography = next(tab for tab in app.tabs if tab.label == '국가·지역')
        self.assertEqual(set(geography.dataframe[0].value['회사']), {'LLY', 'MRK', 'PFE'})

    def test_indication_filter_reuses_full_product_revenue(self):
        app = self.app()
        app.selectbox(key='revenue_indication').set_value('breast').run()
        indications = next(tab for tab in app.tabs if tab.label == '적응증')
        self.assertEqual(set(indications.dataframe[0].value['품목']), {'Verzenio', 'Ibrance'})
        self.assertIn('제품 전체 매출 (십억 달러)', indications.dataframe[0].value.columns)
        self.assertTrue(any('배분된 매출은 공시되지 않았습니다' in item.value for item in indications.caption))

    def test_drug_search_matches_korean_ingredient_and_fda_brand(self):
        app = self.app()
        app.radio(key='nora_mode').set_value('drugs').run()
        app.text_input(key='drug_query').set_value('세마글루티드').run()
        self.assertEqual(set(app.dataframe[0].value['제품명']), {'Ozempic', 'Wegovy', 'Rybelsus'})
        self.assertEqual(len(app.dataframe), 1)
        app.text_input(key='drug_query').set_value('Lamictal').run()
        result = app.dataframe[0].value.iloc[0]
        self.assertEqual(result['제품명'].casefold(), 'lamictal')
        self.assertEqual(result['성분명'].casefold(), 'lamotrigine')
        self.assertTrue(result['의약품 출처'].startswith('https://'))
        self.assertFalse(app.exception)

    def test_ingredient_search_shows_one_reported_family_for_multiple_brands(self):
        app = self.app()
        app.radio(key='nora_mode').set_value('drugs').run()
        app.text_input(key='drug_query').set_value('시타글립틴').run()
        self.assertEqual(set(app.dataframe[0].value['제품명']), {'Januvia', 'Janumet'})
        self.assertEqual(app.dataframe[1].value['품목'].tolist(), ['Januvia / Janumet'])
        self.assertFalse(app.exception)

    def test_product_filter_can_continue_in_drug_search(self):
        app = self.app()
        app.text_input(key='product_query').set_value('키트루다').run()
        products = next(tab for tab in app.tabs if tab.label == '주요 품목')
        self.assertEqual(products.dataframe[0].value['품목'].tolist(), ['Keytruda'])

        app.text_input(key='product_query').set_value('타이레놀').run()
        button = next(button for button in app.button if button.label == '전체 의약품에서 검색')
        button.click().run()
        self.assertEqual(app.radio(key='nora_mode').value, 'drugs')
        self.assertEqual(app.text_input(key='drug_query').value, '타이레놀')
        self.assertEqual(app.dataframe[0].value['제품명'].tolist(), ['Tylenol'])

    def test_drug_search_opens_the_linked_company_and_keeps_the_filter(self):
        app = self.app()
        app.radio(key='nora_mode').set_value('drugs').run()
        app.text_input(key='drug_query').set_value('키트루다').run()
        app.selectbox(key='drug_revenue_year').set_value(2024).run()
        app.button(key='drug_to_company_comparison').click().run()
        self.assertEqual(app.multiselect(key='nora_selected').value, ['MRK'])
        self.assertEqual(app.selectbox(key='nora_year').value, 2024)
        self.assertEqual(app.text_input(key='product_query').value, '키트루다')
        product_tab = next(tab for tab in app.tabs if tab.label == '주요 품목')
        keytruda = product_tab.dataframe[0].value.iloc[0]
        self.assertAlmostEqual(keytruda['회사 성장 기여도 (%p)'], 4471 / 60115 * 100)

    def test_competition_pipeline_assumptions_and_stress_share_company_context(self):
        app = self.app()
        app.selectbox(key='pipeline_comparison_indication').set_value('lung').run()
        pipeline = next(tab for tab in app.tabs if tab.label == '파이프라인')
        competition = pipeline.dataframe[1].value
        self.assertTrue({'MRK', 'LLY', 'PFE'}.issubset(set(competition['회사'])))
        self.assertTrue(competition['공시 원문'].str.startswith('https://www.sec.gov/').all())
        app.selectbox(key='pipeline_scenario_program_LLY').set_value(('LLY', 'Eloralintide', 'Obesity')).run()
        app.number_input(key='pipeline_probability_LLY_Eloralintide_Obesity_2025').set_value(50).run()
        app.number_input(key='pipeline_sales_LLY_Eloralintide_Obesity_2025').set_value(6).run()
        app.number_input(key='risk_stress_LLY_2025_principal').set_value(25).run()
        self.assertFalse(app.exception)
        valuation = next(tab for tab in app.tabs if tab.label == '기업가치').dataframe[1].value
        forecast = valuation[(valuation['회사'] == 'LLY') & (valuation['시나리오'] == '기준')]
        self.assertAlmostEqual(forecast.iloc[0]['파이프라인 매출 (십억 달러)'], 1.0)
        risk = next(tab for tab in app.tabs if tab.label == '리스크')
        self.assertTrue(any('LLY · 2026년에 원금 상환 커버리지' in item.value for item in risk.warning))
        annual = risk.dataframe[-1].value
        first_year = annual[(annual['회사'] == 'LLY') & (annual['연도'] == 2026)].iloc[0]
        self.assertAlmostEqual(first_year['기준 대비 파이프라인 매출 감소'], 1.0)
        self.assertAlmostEqual(first_year['원금 상환액'], 26.632)


if __name__=='__main__':
    unittest.main()
