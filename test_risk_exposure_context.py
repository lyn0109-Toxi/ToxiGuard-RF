"""Focused regression tests for stress-input reference context."""
import ast
from pathlib import Path
import unittest
from unittest.mock import MagicMock
from streamlit.testing.v1 import AppTest


PATH=Path(__file__).with_name('issuer_risk_ui.py')


def run_inputs(tickers,year,totals,sales,lang='en',previous=None):
    """Run the exact production function against simulated Streamlit widgets."""
    tree=ast.parse(PATH.read_text(encoding='utf-8'))
    names={'EXPOSURE_REFERENCES','EXPOSURE_OVERRIDES','DEBT_REFERENCES'}
    nodes=[node for node in tree.body if isinstance(node,ast.Assign) and
           any(isinstance(t,ast.Name) and t.id in names for t in node.targets)]
    nodes += [node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='render_stress_inputs']
    fake=MagicMock()
    previous=previous or {}
    requested=[]
    def number_input(*args,**kwargs):
        requested.append(kwargs)
        return previous.get(kwargs['key'],kwargs['value'])
    def columns(count):
        result=[MagicMock() for _ in range(count)]
        for column in result: column.number_input.side_effect=number_input
        return result
    fake.columns.side_effect=columns
    get_sales=MagicMock(return_value=sales)
    env={'st':fake,'bi':lambda en,ko: ko if lang=='ko' else en,'product_comparison':get_sales}
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(PATH),'exec'),env)
    result=env['render_stress_inputs'](tickers,year,totals,{})
    return result,fake,requested,get_sales


class ExposureContextTests(unittest.TestCase):
    def test_streamlit_unknown_reference_keeps_edit_across_language_change(self):
        script = f'''\
import ast
from pathlib import Path
import streamlit as st
lang=st.radio("Language",["en","ko"],key="test_language")
tree=ast.parse(Path({str(PATH)!r}).read_text(encoding="utf-8"))
names={{"EXPOSURE_REFERENCES","EXPOSURE_OVERRIDES","DEBT_REFERENCES"}}
nodes=[n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in names for t in n.targets)]
nodes += [n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="render_stress_inputs"]
scope={{"st":st,"bi":lambda en,ko: ko if lang=="ko" else en,"product_comparison":lambda *args: []}}
exec(compile(ast.Module(body=nodes,type_ignores=[]),"issuer_risk_ui.py","exec"),scope)
scope["render_stress_inputs"](["UNKNOWN"],2024,{{"UNKNOWN":10.}},{{}})
'''
        app=AppTest.from_string(script,default_timeout=10).run()
        self.assertEqual(len(app.exception),0)
        key='risk_stress_UNKNOWN_2024_exposure'
        self.assertEqual(app.number_input(key=key).value,0.)
        self.assertTrue(any('initial 0' in item.value and 'not evidence' in item.value for item in app.warning))
        app.number_input(key=key).set_value(3.2).run()
        self.assertEqual(len(app.exception),0)
        self.assertEqual(app.number_input(key=key).value,3.2)
        app.radio(key='test_language').set_value('ko').run()
        self.assertEqual(len(app.exception),0)
        self.assertEqual(app.number_input(key=key).value,3.2)
        self.assertTrue(any('최초 0' in item.value and '증거가 아닙니다' in item.value for item in app.warning))

    def test_missing_for_unsupported_and_missing_sale_bilingual(self):
        for lang in ('en','ko'):
            for ticker,sales in [('UNKNOWN',[]),('LLY',[]),('LLY',[{'ticker':'LLY','product':'Trulicity','revenue':None,'source':'https://example.test'}])]:
                with self.subTest(lang=lang,ticker=ticker,sales=sales):
                    result,fake,_,_=run_inputs([ticker],2024,{ticker:10.},sales,lang)
                    msg=fake.warning.call_args.args[0]
                    for word in (('불러온 자료','미확인','최초 0','증거가 아닙니다','기존 세션') if lang=='ko' else ('No matching disclosed reference','was loaded','initial 0','not evidence','existing session')):
                        self.assertIn(word,msg)
                    self.assertEqual(result[ticker]['exposed_revenue'],0.)

    def test_reference_amount_including_zero_is_not_missing(self):
        for amount in (0.,3.5):
            with self.subTest(amount=amount):
                sale={'ticker':'LLY','product':'Trulicity','revenue':amount,'source':'https://example.test/filing'}
                result,fake,_,_=run_inputs(['LLY'],2024,{'LLY':10.},[sale])
                fake.warning.assert_not_called()
                self.assertEqual(result['LLY']['exposed_revenue'],amount)
                self.assertTrue(any('FY2024' in x.args[0] and f'{amount:,.3f}' in x.args[0] and 'https://example.test/filing' in x.args[0] for x in fake.caption.call_args_list))

    def test_cap_reports_reference_and_initial_but_keeps_session_value(self):
        sale={'ticker':'MRK','product':'Keytruda','revenue':20.,'source':'https://example.test/filing'}
        for lang in ('en','ko'):
            with self.subTest(lang=lang):
                key='risk_stress_MRK_2025_exposure'
                result,fake,requests,_=run_inputs(['MRK'],2025,{'MRK':10.},[sale],lang,{key:7.})
                msg=fake.warning.call_args.args[0]
                self.assertIn('18.829',msg); self.assertIn('10.000',msg)
                self.assertIn('기존 세션 입력값은 유지될 수' if lang=='ko' else 'existing session value may be retained',msg)
                self.assertEqual(result['MRK']['exposed_revenue'],7.)
                self.assertEqual(next(r['value'] for r in requests if r['key']==key),10.)

    def test_separate_company_and_year_keys_and_existing_input(self):
        sales=[{'ticker':'MRK','product':'Keytruda','revenue':8.,'source':'https://example.test/mrk'},
               {'ticker':'LLY','product':'Trulicity','revenue':4.,'source':'https://example.test/lly'}]
        previous={'risk_stress_MRK_2024_exposure':2.,'risk_stress_LLY_2024_exposure':3.}
        result,fake,requests,get_sales=run_inputs(['MRK','LLY'],2024,{'MRK':20.,'LLY':20.},sales,previous=previous)
        self.assertEqual((result['MRK']['exposed_revenue'],result['LLY']['exposed_revenue']),(2.,3.))
        self.assertEqual({r['key'] for r in requests if r['key'].endswith('_exposure')},set(previous))
        get_sales.assert_called_once_with(['MRK','LLY'],2024,{'MRK':20.,'LLY':20.},'us')
        fake.warning.assert_not_called()


if __name__=='__main__':
    unittest.main()
