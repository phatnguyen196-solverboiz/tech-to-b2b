from copy import deepcopy
import unittest
from unittest.mock import Mock

from tech_to_b2b.contracts import ValidationError
from tech_to_b2b.discovery import LENSES, run_discovery
from tech_to_b2b.model import ModelError


def candidate(index):
    mechanisms = ['Match dispatch to route slots', 'Infer a missed scan from gaps', 'Batch unused return slots']
    queries = ['dispatch route matching software', 'detect missing parcel scans', 'reallocate return slots']
    return {
        'title': mechanisms[index], 'capability_id': 'T1', 'problem_id': 'B1', 'buyer': 'Fleet manager',
        'customer_event': 'A vehicle misses a scheduled transfer', 'mechanism': mechanisms[index],
        'incumbent': 'Transport planning software', 'cheap_alternative': 'A saved dispatch spreadsheet',
        'difference_hypothesis': f'Using {mechanisms[index]} might recover more missed transfers.',
        'prior_art_queries': [queries[index], f'{queries[index]} spreadsheet'],
        'pilot': {
            'population': 'Missed transfers on a fixed historical week',
            'comparator': 'An existing dispatch spreadsheet on the same transfers',
            'measurement': 'Recovered transfers', 'unit': 'percentage points of improvement',
            'direction': 'at_least', 'threshold': 5, 'kill_criterion': 'Stop below five percentage points.',
        },
    }


def source(number):
    return {
        'id': f'S{number}', 'title': f'Existing implementation {number}', 'kind': 'docs',
        'date': '', 'provenance': 'Publisher documentation',
        'excerpt': f'Module {number} processes transfer records using scheduled slots.',
        'url': f'https://example.com/docs/{number}',
    }


def assessment(index, status='undecided', anchors=()):
    return {
        'candidate_id': f'D{index}', 'status': status, 'closest_precedent': 'Existing scheduling module',
        'comparison': 'An observed scheduling mechanism', 'next_test': 'Replay the same transfers.',
        'anchors': list(anchors),
    }


def anchor(record):
    return {'source_id': record['id'], 'quote': record['excerpt']}


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.context = {
            'topic': 'Linehaul', 'technology': {'capabilities': [{'id': 'T1'}]},
            'business': {'problems': [{'id': 'B1'}]},
        }
        self.model = Mock()
        self.search = Mock()

    def test_independent_generation_focused_queries_and_ordered_anchored_verdicts(self):
        statuses = ['incumbent_match', 'undecided', 'testable_difference']
        records = [source(index) for index in range(1, 4)]
        expected_context = deepcopy(self.context)
        calls = []

        def respond(stage, payload):
            calls.append(stage)
            if stage == 'diverge':
                index = LENSES.index(payload['lens'])
                self.assertEqual(set(payload), {'context', 'lens'})
                self.assertEqual(payload['context'], expected_context)
                payload['context']['topic'] = 'Drift in one lens'
                return {'candidate': candidate(index)}
            self.assertEqual(stage, 'differentiate')
            self.assertEqual(
                payload['prior_art_by_candidate'], {f'D{i}': [records[i - 1]] for i in range(1, 4)},
            )
            return {'assessments': [
                assessment(i, statuses[i - 1], [anchor(records[i - 1])]) for i in (3, 1, 2)
            ]}

        self.model.run.side_effect = respond
        self.search.side_effect = [([record], ['Budget reached']) for record in records]
        result, evidence, notes = run_discovery(self.model, self.context, self.search, per_candidate_limit=2)
        self.assertEqual(calls, ['diverge'] * 3 + ['differentiate'])
        self.assertEqual(self.context, expected_context)
        self.assertEqual(result['status'], 'completed')
        self.assertEqual([row['id'] for row in result['candidates']], ['D1', 'D2', 'D3'])
        self.assertEqual([row['lens'] for row in result['candidates']], list(LENSES))
        self.assertEqual([row['status'] for row in result['assessments']], statuses)
        self.assertEqual(evidence, records)
        self.assertEqual(notes, [f'D{i}: Budget reached' for i in range(1, 4)])
        self.assertEqual([call.args for call in self.search.call_args_list],
                         [(candidate(i)['prior_art_queries'], 2) for i in range(3)])
        self.assertTrue(all(row['status'] == 'sources_found' for row in result['searches']))

    def run_one(self, judgment, found=(), collector=True):
        self.model.run.side_effect = [
            {'candidate': candidate(0)}, {'candidate': None}, {'candidate': None},
            {'assessments': [judgment]}, {'assessments': [judgment]},
        ]
        self.search.return_value = (list(found), [])
        return run_discovery(self.model, self.context, self.search if collector else None)

    def test_no_sources_return_gap_and_distinguish_skipped_search(self):
        for enabled in (True, False):
            with self.subTest(enabled=enabled):
                result, sources, _ = self.run_one(assessment(1), collector=enabled)
                self.assertEqual(result['searches'][0]['status'], 'no_results' if enabled else 'not_searched')
                verdict = result['assessments'][0]
                self.assertEqual(verdict['status'], 'undecided')
                self.assertNotIn('Existing scheduling module', verdict['closest_precedent'])
                self.assertNotIn('observed', verdict['comparison'])
                self.assertEqual(sources, [])
        self.assertEqual(self.search.call_count, 1)

    def test_zero_budget_skips_collection(self):
        self.model.run.side_effect = [
            {'candidate': None}, {'candidate': None}, {'candidate': candidate(2)},
            {'assessments': [assessment(3)]},
        ]
        result, _, _ = run_discovery(self.model, self.context, self.search, per_candidate_limit=0)
        self.assertEqual(result['candidates'][0]['id'], 'D3')
        self.assertEqual(result['searches'][0]['status'], 'not_searched')
        self.search.assert_not_called()

    def test_no_context_or_all_abstentions_do_not_trigger_search_or_judgment(self):
        result, _, _ = run_discovery(self.model, {}, self.search)
        self.assertEqual(result['status'], 'insufficient_context')
        self.model.run.assert_not_called()
        self.model.run.return_value = {'candidate': None}
        result, _, _ = run_discovery(self.model, self.context, self.search)
        self.assertEqual(result['status'], 'no_candidates')
        self.assertEqual(result['assessments'], [])
        self.assertEqual([row['lens'] for row in result['skipped_lenses']], list(LENSES))
        self.assertEqual(self.model.run.call_count, 3)
        self.search.assert_not_called()

    def test_reworded_title_alone_does_not_create_a_competing_idea(self):
        proposal = candidate(0)
        self.model.run.side_effect = [
            {'candidate': proposal}, {'candidate': {**proposal, 'title': 'Different label'}},
            {'candidate': None}, {'assessments': [assessment(1)]},
        ]
        result, _, _ = run_discovery(self.model, self.context, None)
        self.assertEqual([row['id'] for row in result['candidates']], ['D1'])
        self.assertEqual(result['skipped_lenses'][0], {'lens': LENSES[1], 'reason': 'duplicate'})

    def test_malformed_hypotheses_are_rejected_before_queries_leave(self):
        values = [
            {**candidate(0), 'prior_art_queries': ['same', 'SAME']},
            {**candidate(0), 'prior_art_queries': ['https://example.com/private']},
            {**candidate(0), 'prior_art_queries': ['x' * 301]},
            {**candidate(0), 'capability_id': 'T99'}, {**candidate(0), 'problem_id': 'B99'},
            {**candidate(0), 'pilot': {**candidate(0)['pilot'], 'threshold': float('nan')}},
        ]
        for field in ('buyer', 'customer_event', 'mechanism', 'incumbent', 'cheap_alternative'):
            values.append({key: value for key, value in candidate(0).items() if key != field})
        for field in ('comparator', 'measurement', 'kill_criterion'):
            values.append({**candidate(0), 'pilot': {
                key: value for key, value in candidate(0)['pilot'].items() if key != field
            }})
        for value in values:
            with self.subTest(value=value):
                self.model.run.return_value = {'candidate': value}
                with self.assertRaises(ValidationError):
                    run_discovery(self.model, self.context, self.search)
        self.search.assert_not_called()

    def test_distinct_candidates_can_share_independently_generated_queries(self):
        rows = [candidate(0), candidate(1)]
        rows[1]['prior_art_queries'] = rows[0]['prior_art_queries']
        self.model.run.side_effect = [{'candidate': row} for row in [*rows, None]]
        self.search.return_value = ([], [])
        result, _, _ = run_discovery(self.model, self.context, self.search)
        self.assertEqual([row['id'] for row in result['candidates']], ['D1', 'D2'])
        self.assertEqual(self.search.call_count, 2)

    def test_wrong_scope_quote_or_unsubstantiated_verdict_fails_closed(self):
        item = source(1)
        for judgment in (
            assessment(1, 'incumbent_match', [anchor(source(2))]),
            assessment(1, 'testable_difference', [{'source_id': item['id'], 'quote': 'A fabricated match in the documentation.'}]),
            assessment(1, 'testable_difference', [{'source_id': item['id'], 'quote': 'Module 1'}]),
            assessment(1, 'incumbent_match', [{'source_id': item['id'], 'quote': item['excerpt'].replace(' ', '  ')}]),
            assessment(1, 'testable_difference'), assessment(1, 'globally_novel', [anchor(item)]),
        ):
            with self.subTest(judgment=judgment), self.assertRaises(ValidationError):
                self.run_one(judgment, [item])
        snippet = {**item, 'provenance': 'Tavily search excerpt; verify material claims against the publisher.'}
        result, _, _ = self.run_one(assessment(1, 'incumbent_match', [anchor(snippet)]), [snippet])
        self.assertEqual(result['assessments'][0]['status'], 'undecided')
        self.assertNotIn('differentiate', [call.args[0] for call in self.model.run.call_args_list[-3:]])

    def test_cannot_borrow_another_candidates_source(self):
        records = [source(1), source(2)]
        self.search.side_effect = [([record], []) for record in records]
        self.model.run.side_effect = [
            {'candidate': candidate(0)}, {'candidate': candidate(1)}, {'candidate': None},
            {'assessments': [assessment(1, 'incumbent_match', [anchor(records[1])]), assessment(2)]},
            {'assessments': [assessment(1, 'incumbent_match', [anchor(records[1])]), assessment(2)]},
        ]
        with self.assertRaisesRegex(ValidationError, 'quote'):
            run_discovery(self.model, self.context, self.search)

    def test_incomplete_duplicate_or_unknown_assessments_are_rejected(self):
        self.search.return_value = ([source(1)], [])
        for values in ([], [assessment(2)], [assessment(1), assessment(1)]):
            self.model.run.side_effect = [
                {'candidate': candidate(0)}, {'candidate': None}, {'candidate': None},
                {'assessments': values}, {'assessments': values},
            ]
            with self.subTest(values=values), self.assertRaises(ValidationError):
                run_discovery(self.model, self.context, self.search)

    def test_unexpected_search_budget_and_colliding_source_ids_fail_closed(self):
        for limit in (False, -1, 3):
            with self.subTest(limit=limit), self.assertRaises(ValidationError):
                run_discovery(self.model, self.context, self.search, per_candidate_limit=limit)
        with self.assertRaisesRegex(ValidationError, 'prior_art'):
            self.run_one(assessment(1), [source(1), source(2)])
        self.model.run.side_effect = [{'candidate': candidate(i)} for i in range(3)]
        self.search.side_effect = [([source(1)], []), ([{**source(2), 'id': 'S1'}], [])]
        with self.assertRaisesRegex(ValidationError, 'ID S1'):
            run_discovery(self.model, self.context, self.search)

    def test_provider_failure_uses_existing_error_type(self):
        self.model.run.side_effect = ModelError('Provider failed', retryable=True)
        with self.assertRaisesRegex(ModelError, 'Provider failed'):
            run_discovery(self.model, self.context, self.search)
        self.search.assert_not_called()
