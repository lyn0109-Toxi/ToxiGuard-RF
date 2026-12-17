"""Synthetic source-trace checks for product growth display."""
import ast
import json
from pathlib import Path
import unittest
from unittest.mock import MagicMock

import pandas as pd

PATH=Path(__file__).with_name('product_revenue_ui.py')


def helper(language):
    node=next(n for n in ast.parse(PATH.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='_growth_evidence_frame')
    scope={'pd':pd,'bi':lambda en,ko: ko if language=='ko' else en}
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(PATH),'exec'),scope)
    return scope[node.name]


class ProductGrowthEvidenceTests(unittest.TestCase):
    def test_display_uses_model_actual_prior_and_cagr_sources(self):
        tree=ast.parse(PATH.read_text())
        nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('_cagr_start_year','product_comparison')]
        snapshot={'years':[2023,2024,2025], 'companies':{'AAA':{
            'sources':{'current':'https://example.org/current','prior':'https://example.org/older'},
            'prior_source_through':2023, 'products':{'A':{'world':[120.,140.,150.]}}}}}
        scope={'json':json,'SNAPSHOT':MagicMock(read_text=MagicMock(return_value=json.dumps(snapshot))),
               '_company_revenue_series':lambda market:{}}
        exec(compile(ast.Module(body=nodes,type_ignores=[]),str(PATH),'exec'),scope)
        records=scope['product_comparison'](['AAA'],2025,{})
        self.assertAlmostEqual(records[0]['growth'],(150/140-1)*100)
        table=helper('en')(pd.DataFrame(records),2025)
        self.assertEqual(table['Prior revenue (USD bn)'].iloc[0],.14)
        self.assertEqual(table['Prior source'].iloc[0],'https://example.org/current')
        self.assertEqual(table['CAGR starting fiscal year'].iloc[0],2023)
        self.assertEqual(table['CAGR starting revenue (USD bn)'].iloc[0],.12)
        self.assertEqual(table['CAGR starting source'].iloc[0],'https://example.org/older')

    def test_bilingual_years_sources_and_missing_are_preserved(self):
        rows=[dict(ticker='AAA',product='A',revenue=2.,source='https://example.org/current',prior_revenue=1.,
                   prior_source='https://example.org/prior',cagr_start_year=2023,cagr_base_revenue=.5,
                   cagr_base_source='https://example.org/start'),
              dict(ticker='BBB',product='B',revenue=0.,source='https://example.org/other',prior_revenue=None,
                   prior_source=None,cagr_start_year=None,cagr_base_revenue=None,cagr_base_source=None)]
        frame=pd.DataFrame(rows); before=frame.copy(deep=True)
        for lang in ('en','ko'):
            with self.subTest(lang=lang):
                result=helper(lang)(frame,2025)
                names=(['비교 회계연도','전년 회계연도','CAGR 시작 회계연도','비교 연도 매출 (십억 달러)',
                        '전년 매출 (십억 달러)','전년 출처','CAGR 시작 연도 매출 (십억 달러)','CAGR 시작 연도 출처'] if lang=='ko' else
                       ['Comparison fiscal year','Prior fiscal year','CAGR starting fiscal year','Current revenue (USD bn)',
                        'Prior revenue (USD bn)','Prior source','CAGR starting revenue (USD bn)','CAGR starting source'])
                current,prior,start,value,prev,prevsrc,base,basesrc=names
                self.assertEqual(result[current].tolist(),[2025,2025]); self.assertEqual(result[prior].tolist(),[2024,2024])
                self.assertEqual(result[start].iloc[0],2023); self.assertTrue(pd.isna(result[start].iloc[1]))
                self.assertEqual(result[value].iloc[1],0.)
                self.assertEqual(result[prev].iloc[0],1.); self.assertTrue(pd.isna(result[prev].iloc[1]))
                self.assertEqual(result[prevsrc].iloc[0],'https://example.org/prior')
                self.assertTrue(pd.isna(result[prevsrc].iloc[1]))
                self.assertEqual(result[base].iloc[0],.5); self.assertTrue(pd.isna(result[base].iloc[1]))
                self.assertEqual(result[basesrc].iloc[0],'https://example.org/start')
        pd.testing.assert_frame_equal(frame,before)

if __name__=='__main__':
    unittest.main()
