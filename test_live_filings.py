"""Drive the official filing lookup UI with deterministic provider responses."""
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from sec_company_source import SecCompanySourceError


class LiveFilingsTests(unittest.TestCase):
    def app(self):
        return AppTest.from_file('streamlit_app.py', default_timeout=18).run()

    def test_sec_company_comparison_handoff_and_refresh_failure(self):
        app = self.app()
        app.multiselect(key='nora_selected').set_value(['MRK']).run()
        app.button(key='nora_open_live_filings').click().run()
        self.assertEqual(app.radio(key='nora_mode').value, 'live_filings')
        self.assertEqual(app.selectbox(key='live_sec_ticker').value, 'MRK')
        result = {
            'profile': {'name': 'Merck & Co., Inc.', 'cik': '0000310158'},
            'filings': [{'form': '8-K', 'filing_date': '2026-12-04', 'report_date': '2026-12-01',
                         'source_url': 'https://www.sec.gov/Archives/edgar/data/310158/index.htm',
                         'document_url': ''}],
            'source_url': 'https://data.sec.gov/submissions/CIK0000310158.json',
            'retrieved_at': '2026-12-07T00:00:00+00:00',
        }
        with patch('live_filings_ui.fetch_company_information', return_value=result):
            app.button(key='live_sec_refresh').click().run()
        self.assertEqual(app.dataframe[1].value.iloc[0]['접수일'], '2026-12-04')
        self.assertEqual(app.dataframe[1].value.iloc[0]['보고 기준일'], '2026-12-01')
        with patch('live_filings_ui.fetch_company_information',
                   side_effect=SecCompanySourceError('proxy', 'Connection unavailable')):
            app.button(key='live_sec_refresh').click().run()
        self.assertEqual(app.dataframe[1].value.iloc[0]['공시'], '8-K')
        self.assertTrue(any('마지막 성공 조회' in caption.value for caption in app.caption))
        app.selectbox(key='live_sec_ticker').set_value('PFE').run()
        self.assertEqual(len(app.dataframe), 0)
        self.assertFalse(app.exception)

    def test_dart_missing_key_makes_no_request(self):
        app = self.app()
        app.radio(key='nora_mode').set_value('live_filings').run()
        with patch('live_filings_ui.setting', return_value=''), patch('opendart_source.fetch_company') as fetch:
            app.radio(key='live_filings_source').set_value('dart').run()
        self.assertTrue(any('OPENDART_API_KEY' in item.value for item in app.info))
        fetch.assert_not_called()

    def test_dart_direct_id_produces_source_linked_consolidated_amounts(self):
        app = self.app()
        app.radio(key='nora_mode').set_value('live_filings').run()
        profile = {'corp_name': '테스트 회사', 'corp_code': '00000001', 'stock_code': '000001'}
        filing = {'rcept_dt': '20260401', 'report_nm': '사업보고서',
                  'source_url': 'https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20260401000001'}
        with patch('live_filings_ui.setting', return_value='test-configured-key'):
            app.radio(key='live_filings_source').set_value('dart').run()
            app.text_input(key='live_dart_query').set_value('00000001').run()
            year = app.selectbox(key='live_dart_year').value
            annual = {
                'fiscal_year': year,
                'metrics': {'revenue': {'value': 123456789, 'currency': 'KRW',
                                        'source_url': filing['source_url']}},
            }
            with (patch('opendart_source.fetch_company', return_value=profile),
                  patch('opendart_source.fetch_filings', return_value=[filing]),
                  patch('opendart_source.fetch_annual', return_value=annual) as fetch_annual):
                app.button(key='live_dart_refresh').click().run()
            fetch_annual.assert_called_once_with('00000001', year, 'test-configured-key')
        self.assertEqual(app.dataframe[1].value.iloc[0]['접수일'], '2026-04-01')
        self.assertEqual(app.dataframe[2].value.iloc[0]['공시 금액'], '123,456,789')
        self.assertEqual(app.dataframe[2].value.iloc[0]['공시 원문'], filing['source_url'])
        self.assertFalse(app.exception)
