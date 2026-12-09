"""Tests for indication-map disclosure and unmodified selection semantics."""
import copy
import importlib.util
import json
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

from indication_embedding import embed_indications

# This focused work copy does not contain the separate product UI module.
_stubbed = importlib.util.find_spec('product_revenue_ui') is None
if _stubbed:
    _product_stub = types.ModuleType('product_revenue_ui')
    _product_stub.product_comparison = lambda *_: []
    sys.modules['product_revenue_ui'] = _product_stub
import indication_revenue_ui as ui
if _stubbed:
    del sys.modules['product_revenue_ui']


class IndicationDisclosureTests(unittest.TestCase):
    def setUp(self):
        self.catalog = [dict(id=x, area='oncology', title_en=title, title_ko=ko,
                             text=words, products=[])
                        for x,title,ko,words in [
                            ('a','Selected','선택','lung cancer'),
                            ('b','Neighbor','인접','lung tumor'),
                            ('c','Unrelated','무관','influenza infection'),
                            ('d','Third','셋째','tumor cell'),
                            ('e','Fourth','넷째','lung cell')]]
        self.layout = {x['id']: {'x': 0., 'y': 0., 'neighbors': []} for x in self.catalog}
        self.layout['a']['neighbors'] = [('b', .101), ('d', .10), ('e', .0999), ('c', 0.)]

    def test_bilingual_disclosure_score_threshold_and_selection(self):
        original = copy.deepcopy(self.layout)
        for lang in ('en', 'ko'):
            with self.subTest(lang=lang):
                fake = MagicMock()
                fake.session_state = {ui.INDICATION_KEY: 'a'}
                fake.selectbox.return_value = 'a'
                with patch.object(ui, 'st', fake), patch.object(ui, 'bi', side_effect=lambda en,ko: ko if lang=='ko' else en), \
                     patch.object(ui, 'CATALOG', MagicMock(read_text=MagicMock(return_value=json.dumps(self.catalog)))), \
                     patch.object(ui, 'embed_indications', return_value=self.layout) as embedding, \
                     patch.object(ui, 'product_comparison', return_value=[]) as products, \
                     patch.object(ui, '_render_map'), patch.object(ui, '_render_products') as displayed:
                    ui.render(['AAA'], 2025)
                captions = [call.args[0] for call in fake.caption.call_args_list]
                text = '\n'.join(captions)
                if lang == 'en':
                    for term in ['English description word similarity','0–1','0.10','source text and product labels',
                                 'clinical relevance','therapeutic equivalence','safety','approval','predicted probability']:
                        self.assertIn(term, text)
                    self.assertIn('Neighbor (0.10)', text)
                    self.assertIn('Third (0.10)', text)
                    self.assertNotIn('Fourth (', text)
                    self.assertNotIn('Unrelated (', text)
                else:
                    for term in ['영문 설명의 단어 유사도','0–1','0.10','원문과 제품 허가사항',
                                 '임상적 관련성','치료 동등성','안전성','허가 여부','예측 확률']:
                        self.assertIn(term, text)
                    self.assertIn('인접 (0.10)', text)
                    self.assertIn('셋째 (0.10)', text)
                    self.assertNotIn('넷째 (', text)
                    self.assertNotIn('무관 (', text)
                self.assertNotIn('10%', text)
                self.assertEqual(fake.session_state[ui.INDICATION_KEY], 'a')
                embedding.assert_called_once_with(self.catalog)
                products.assert_called_once_with(['AAA'], 2025, {})
                self.assertEqual(displayed.call_args.args[1]['id'], 'a')
        self.assertEqual(self.layout, original)

    def test_real_embedding_preserves_word_based_ranking(self):
        layout = embed_indications(self.catalog)
        scores = dict(layout['a']['neighbors'])
        self.assertGreater(scores['b'], scores['c'])
        self.assertEqual(scores['c'], 0.)
        self.assertTrue(all(0. <= value <= 1. for value in scores.values()))


if __name__ == '__main__':
    unittest.main()
