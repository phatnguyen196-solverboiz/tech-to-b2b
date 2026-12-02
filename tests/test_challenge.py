from copy import deepcopy
import unittest

from tech_to_b2b.challenge import challenge_queries, review_delta
from tech_to_b2b.decision import GATES


def review(option_id, **statuses):
    return {'option_id': option_id, 'gates': {**dict.fromkeys(GATES, 'unknown'), **statuses}}


class ChallengeTests(unittest.TestCase):
    def test_queries_use_first_two_distinct_public_seeds(self):
        queries = challenge_queries(['', ' Việt Nam  OCR ', 'việt nam ocr', 'ERP', 'never used'])
        self.assertEqual(queries, [
            'Việt Nam OCR existing software limitations alternatives',
            'ERP implementation case failure data cost',
        ])

    def test_one_long_seed_still_yields_two_bounded_distinct_queries(self):
        queries = challenge_queries(['x' * 500])
        self.assertEqual(len(set(queries)), 2)
        self.assertTrue(all(len(query) <= 380 for query in queries))
        self.assertTrue(queries[0].endswith('existing software limitations alternatives'))
        self.assertTrue(queries[1].endswith('implementation case failure data cost'))
        self.assertEqual(challenge_queries(['', '    ']), [])

    def test_review_delta_keeps_option_order_and_preserves_inputs(self):
        initial = {'reviews': [review('O2', data='confirmed'), review('O1')]}
        revised = {'reviews': [review('O1', advantage='confirmed'), review('O2', data='failed', baseline='confirmed')]}
        originals = deepcopy((initial, revised))

        self.assertEqual(review_delta(initial, revised), [
            {'option_id': 'O2', 'gate': 'data', 'before': 'confirmed', 'after': 'failed'},
            {'option_id': 'O2', 'gate': 'baseline', 'before': 'unknown', 'after': 'confirmed'},
            {'option_id': 'O1', 'gate': 'advantage', 'before': 'unknown', 'after': 'confirmed'},
        ])
        self.assertEqual((initial, revised), originals)
        self.assertEqual(review_delta(initial, deepcopy(initial)), [])
