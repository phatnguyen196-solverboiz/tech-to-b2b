import json
from pathlib import Path
import unittest

from tech_to_b2b.comparison import compare, render_comparison
from tech_to_b2b.contracts import ValidationError


EXAMPLE = Path(__file__).resolve().parents[1] / 'examples' / 'comparison.json'


def observed_comparison(*, cost=90, kind='build'):
    return {
        'label': 'So sánh xử lý đơn', 'basis': 'observed', 'currency': 'VND', 'unit': 'đơn',
        'baseline': 'current', 'volume': 100, 'min_cases': 2, 'min_savings_pct': 10,
        'max_defect_pct': 0,
        'options': [
            {'id': 'current', 'label': 'Đang dùng', 'kind': 'current', 'fixed_cost': 0},
            {'id': 'alternative', 'label': 'Phương án khác', 'kind': kind, 'fixed_cost': 100},
        ],
        'cases': [
            {'id': f'PO-{index}', 'results': {
                'current': {'cost': 100, 'passed': True},
                'alternative': {'cost': cost, 'passed': True},
            }}
            for index in range(2)
        ],
    }


class ComparisonTests(unittest.TestCase):
    def test_simulated_current_option_wins_on_full_cost_and_quality(self):
        result = compare(json.loads(EXAMPLE.read_text(encoding='utf-8')))
        current, bought, built = result['options']
        self.assertEqual(result['status'], 'retain_baseline')
        self.assertEqual(result['recommended'], 'current')
        self.assertGreater(bought['unit_cost'], current['unit_cost'])
        self.assertLess(built['unit_cost'], current['unit_cost'])
        self.assertEqual(built['defects'], 2)
        self.assertFalse(built['quality_eligible'])
        self.assertIn('**Kết luận mô phỏng** · Giữ', render_comparison(result))

    def test_lowest_eligible_option_wins_at_the_savings_threshold_regardless_of_kind(self):
        for kind in ('current', 'buy', 'build'):
            with self.subTest(kind=kind):
                result = compare(observed_comparison(cost=89, kind=kind))
                self.assertEqual(result['status'], 'recommend')
                self.assertEqual(result['recommended'], 'alternative')
                self.assertEqual(result['options'][1]['unit_cost'], 90)
                self.assertEqual(result['options'][1]['savings_pct'], 10)
                self.assertIn('**Kết luận quan sát** · Chọn', render_comparison(result))

    def test_loaded_cost_and_materiality_can_keep_the_incumbent(self):
        result = compare(observed_comparison())
        self.assertEqual(result['recommended'], 'current')
        self.assertEqual(result['reason'], 'below_min_savings')
        self.assertEqual(result['options'][1]['avg_variable_cost'], 90)
        self.assertEqual(result['options'][1]['fixed_cost_per_unit'], 1)

    def test_tied_challengers_above_savings_threshold_do_not_select_a_costlier_incumbent(self):
        payload = observed_comparison(cost=89)
        payload['options'].append({
            'id': 'other', 'label': 'Một cách khác', 'kind': 'buy', 'fixed_cost': 0,
        })
        for case in payload['cases']:
            case['results']['other'] = {'cost': 90, 'passed': True}
        tied = compare(payload)
        self.assertEqual(tied['status'], 'tie')
        self.assertIsNone(tied['recommended'])
        payload['cases'][0]['results']['current']['passed'] = False
        tied = compare(payload)
        self.assertEqual(tied['status'], 'tie')
        self.assertIsNone(tied['recommended'])

    def test_quality_is_a_floor_even_if_the_eligible_choice_is_more_expensive(self):
        payload = observed_comparison(cost=110)
        payload['cases'][0]['results']['current']['passed'] = False
        result = compare(payload)
        self.assertEqual(result['recommended'], 'alternative')
        self.assertEqual(result['reason'], 'incumbent_above_defect_limit')
        payload['cases'][0]['results']['alternative']['passed'] = False
        result = compare(payload)
        self.assertEqual(result['status'], 'no_eligible_option')
        self.assertIsNone(result['recommended'])

    def test_inclusive_quality_limit_and_zero_cost_baseline(self):
        payload = observed_comparison(cost=0)
        payload['max_defect_pct'] = 50
        for case in payload['cases']:
            case['results']['current']['cost'] = 0
        payload['cases'][0]['results']['current']['passed'] = False
        result = compare(payload)
        current, alternative = result['options']
        self.assertEqual(result['recommended'], 'current')
        self.assertTrue(current['quality_eligible'])
        self.assertEqual(alternative['savings_per_unit'], -1)
        self.assertIsNone(alternative['savings_pct'])

    def test_no_decision_below_sample_floor(self):
        for count in (0, 1):
            with self.subTest(count=count):
                payload = observed_comparison(cost=0)
                payload['cases'] = payload['cases'][:count]
                result = compare(payload)
                self.assertEqual(result['status'], 'insufficient_evidence')
                self.assertIsNone(result['recommended'])
                self.assertIn('Chưa đủ số ca ghép cặp.', render_comparison(result))

    def test_rejects_incomplete_or_duplicate_pairs(self):
        payload = observed_comparison()
        payload['cases'][0]['results'].pop('alternative')
        with self.assertRaisesRegex(ValidationError, 'một kết quả cho mỗi phương án'):
            compare(payload)
        payload = observed_comparison()
        payload['cases'].append(payload['cases'][0])
        with self.assertRaisesRegex(ValidationError, 'Mã ca trùng lặp'):
            compare(payload)

    def test_rejects_invalid_observation_values(self):
        for value in (True, -1, '100', float('nan'), float('inf')):
            with self.subTest(value=value):
                payload = observed_comparison(cost=value)
                with self.assertRaisesRegex(ValidationError, 'cost.*số hữu hạn'):
                    compare(payload)
        payload = observed_comparison()
        payload['cases'][0]['results']['current']['passed'] = 1
        with self.assertRaisesRegex(ValidationError, 'passed.*true hoặc false'):
            compare(payload)


if __name__ == '__main__':
    unittest.main()
