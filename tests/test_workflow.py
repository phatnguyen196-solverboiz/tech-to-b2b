import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from tech_to_b2b.contracts import GATES, ValidationError, validate_case, validate_stage
from tech_to_b2b.decision import proposal_fingerprint
from tech_to_b2b.model import ModelError
from tech_to_b2b.report import render_brief, write_outputs
from tech_to_b2b.workflow import run_demo, run_research


DEMO_CASE = Path(__file__).resolve().parents[1] / 'examples' / 'order-intake.json'


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.case = json.loads(DEMO_CASE.read_text(encoding='utf-8'))

    def test_fixture_replays_both_decisions_and_all_sources(self):
        run, evidence = run_demo(self.case)
        self.assertEqual(run['mode'], 'demo')
        self.assertEqual(
            [(row['option_id'], row['status']) for row in run['decisions']],
            [('O1', 'verify_more'), ('O2', 'stop')],
        )
        brief = render_brief(run, evidence)
        self.assertIn('Evidence that could change the decision', brief)
        for source in evidence['technical_sources'] + evidence['business_sources']:
            self.assertIn(source['url'] or source['title'], brief)

    def _make_first_option_ready(self):
        stage = self.case['stages']
        option = stage['options']['options'][0]
        problem = stage['business']['problems'][0]
        self.case['customer_scope'] = 'fixture-customer-a'
        review = stage['review']['reviews'][0]
        quote = 'Nguồn giả lập cho bài kiểm tra quyết định đã xác nhận điều kiện của phương án nháp.'
        self.case['business_sources'].append({
            'id': 'S8', 'title': 'Biên bản giả lập', 'url': '', 'excerpt': quote,
            'kind': 'customer', 'date': '', 'provenance': 'Fixture kiểm thử nội bộ.',
        })
        review['gates'] = dict.fromkeys(GATES, 'confirmed')
        review['source_ids'].append('S8')
        review['grounding'] = [
            {'gate': gate, 'source_id': 'S8', 'quote': quote, 'effect': 'supports'} for gate in GATES
        ]
        self.case['customer_attestations'] = [{
            'proposal_sha256': proposal_fingerprint(option, problem, self.case['customer_scope']), 'gate': gate,
            'state': 'confirmed', 'source_id': 'S8', 'quote': quote,
        } for gate in GATES]
        return option, problem

    def test_positive_verdict_requires_confirmation_of_each_gate(self):
        self._make_first_option_ready()
        run, _ = run_demo(self.case)
        self.assertEqual(run['recommendation']['status'], 'pilot')
        self.case['customer_attestations'].pop()
        run, _ = run_demo(self.case)
        self.assertEqual(run['recommendation']['status'], 'verify_more')
        self.case['customer_attestations'][0]['state'] = 'failed'
        run, _ = run_demo(self.case)
        self.assertEqual(run['recommendation']['status'], 'stop')
        self.assertIsNone(run['recommendation']['option_id'])

    def test_attestations_do_not_transfer_between_proposals_or_revisions(self):
        option, _ = self._make_first_option_ready()
        stage = self.case['stages']
        alternate = {**deepcopy(option), 'id': 'O3', 'title': 'Phương án khác'}
        stage['options']['options'].append(alternate)
        stage['review']['reviews'].append({**deepcopy(stage['review']['reviews'][0]), 'option_id': 'O3'})
        run, _ = run_demo(self.case)
        self.assertEqual({row['option_id']: row['status'] for row in run['decisions']}['O3'], 'verify_more')
        option['integration'] = 'Thay đổi phạm vi tích hợp sau khi xác nhận.'
        run, _ = run_demo(self.case)
        self.assertEqual(run['recommendation']['status'], 'verify_more')
        self.assertTrue(run['warnings'])

    def test_global_flags_and_model_claims_cannot_unlock_pilot(self):
        self.case['customer_inputs'] = dict.fromkeys(GATES, True)
        review = self.case['stages']['review']['reviews'][0]
        review.update(gates=dict.fromkeys(GATES, 'confirmed'), reasons=[], source_ids=[])
        run, _ = run_demo(self.case)
        self.assertTrue(all(status == 'unknown' for status in run['decisions'][0]['gates'].values()))

    def test_attestations_are_scoped_to_customer_record(self):
        self._make_first_option_ready()
        self.case['customer_scope'] = 'fixture-customer-b'
        run, _ = run_demo(self.case)
        self.assertEqual(run['recommendation']['status'], 'verify_more')
        self.assertIn('the proposal version differed', ' '.join(run['warnings']))

    def test_contradictory_sources_keep_gate_open(self):
        self._make_first_option_ready()
        review = self.case['stages']['review']['reviews'][0]
        source = self.case['business_sources'][1]
        review['grounding'].append({
            'gate': 'rights', 'source_id': source['id'], 'quote': source['excerpt'], 'effect': 'contradicts',
        })
        run, _ = run_demo(self.case)
        self.assertEqual(run['recommendation']['gates']['rights'], 'unknown')
        self.assertIn('conflict', run['recommendation']['gate_basis']['rights']['note'])

    def test_public_feature_mention_cannot_stop_observed_customer_rights(self):
        review = self.case['stages']['review']['reviews'][0]
        source = self.case['business_sources'][1]
        review['gates']['rights'] = 'failed'
        review['grounding'] = [{
            'gate': 'rights', 'source_id': source['id'], 'quote': source['excerpt'], 'effect': 'contradicts',
        }]
        run, _ = run_demo(self.case)
        self.assertEqual(run['recommendation']['gates']['rights'], 'unknown')

    def test_non_verbatim_gate_quote_is_rejected(self):
        review = self.case['stages']['review']['reviews'][1]
        review['grounding'][0]['quote'] = 'Bịa ra một đoạn dài có vẻ như nằm trong nguồn.'
        with self.assertRaisesRegex(ValidationError, 'quote'):
            run_demo(self.case)

    def test_same_rank_is_not_resolved_by_candidate_order(self):
        reviews = self.case['stages']['review']['reviews']
        reviews[1]['gates']['rights'] = 'unknown'
        reviews[1]['grounding'] = []
        for _ in range(2):
            run, _ = run_demo(self.case)
            self.assertIsNone(run['recommendation']['option_id'])
            self.assertEqual(run['recommendation']['reason'], 'tie')
            self.case['stages']['options']['options'].reverse()

    def test_invalid_source_or_join_is_rejected(self):
        self.case['stages']['options']['options'][0]['source_ids'] = ['invented']
        with self.assertRaisesRegex(ValidationError, 'invented'):
            validate_case(self.case)
        options = self.case['stages']['options']['options']
        options[0]['source_ids'] = ['S1']
        options[0]['problem_id'] = 'B99'
        with self.assertRaisesRegex(ValidationError, 'B99'):
            validate_case(self.case)
        options[0]['problem_id'] = 'B1'
        with self.assertRaisesRegex(ValidationError, 'missing source'):
            validate_case(self.case)

    def test_invalid_trial_threshold_is_rejected(self):
        self.case['stages']['options']['options'][0]['trial']['threshold'] = 'đủ tốt'
        with self.assertRaisesRegex(ValidationError, 'trial.threshold'):
            validate_case(self.case)

    def test_confirmed_gates_still_require_a_comparable_trial(self):
        option, problem = self._make_first_option_ready()
        del option['trial']
        scope = proposal_fingerprint(option, problem, self.case['customer_scope'])
        for item in self.case['customer_attestations']:
            item['proposal_sha256'] = scope
        run, _ = run_demo(self.case)
        decision = run['recommendation']
        self.assertTrue(all(state == 'confirmed' for state in decision['gates'].values()))
        self.assertEqual(decision['status'], 'verify_more')

    def test_review_matches_every_option_exactly_once(self):
        with self.assertRaisesRegex(ValidationError, 'each proposal'):
            validate_stage('review', {'reviews': []}, options=['O1'])

    def test_live_order_and_validation_retry_use_earlier_outputs(self):
        self.case['customer_notes'] = ['Internal interview notes']
        observed = []
        wrong = deepcopy(self.case['stages']['technology'])
        wrong['capabilities'][0]['source_ids'] = ['S99']

        def respond(stage, context):
            observed.append((stage, context))
            if stage == 'technology' and 'validation_feedback' not in context:
                return wrong
            if stage == 'plan' and context.get('phase') == 'business_focus':
                self.assertIn('capabilities', context['technology'])
                return {**self.case['stages']['plan'], 'business_queries': ['Focused business query']}
            return deepcopy(self.case['stages'][stage])

        model = Mock()
        model.run.side_effect = respond
        collector = Mock()
        collector.collect.return_value = ([], [])
        run, evidence = run_research(self.case, model, collector)

        self.assertEqual(run['mode'], 'research')
        self.assertEqual(len(evidence['technical_sources']), 3)
        self.assertEqual(run['business_search_plan']['business_queries'], ['Focused business query'])
        self.assertEqual([stage for stage, _ in observed], [
            'plan', 'technology', 'technology', 'plan', 'business', 'options', 'review',
        ])
        self.assertIn('S99', observed[2][1]['validation_feedback'])
        self.assertNotIn('customer_notes', observed[0][1])
        self.assertNotIn('customer_notes', observed[3][1])
        self.assertEqual(collector.collect.call_args_list[1].kwargs['queries'], ['Focused business query'])

    def test_no_candidate_still_generates_a_brief(self):
        stages = self.case['stages']
        stages['technology'] = {'capabilities': [], 'unknowns': ['Thiếu bằng chứng kỹ thuật.']}
        stages['options'] = {'options': []}
        stages['review'] = {'reviews': []}
        run, evidence = run_demo(self.case)
        self.assertEqual(run['recommendation']['option_id'], None)
        self.assertIn('did not identify an option', render_brief(run, evidence))

    def test_live_discovery_attaches_a_supported_direction_beside_a_conventional_option(self):
        stages = self.case['stages']
        self.case['customer_notes'] = ['PRIVATE INTERVIEW WORDS']
        source = {
            'title': 'Fixture incumbent', 'url': 'https://example.org/fixture-incumbent',
            'excerpt': 'This fixture comparator requests a complete purchase order before running OCR.',
            'kind': 'market', 'date': '', 'provenance': 'Direct public source fetch fixture.',
        }
        original = deepcopy(stages['options']['options'][0])
        query = 'fixture incumbent purchase order partial intake'
        candidate = {
            'title': 'Kiểm riêng một dòng bị thiếu',
            'capability_id': original['capability_ids'][0], 'problem_id': original['problem_id'],
            'buyer': 'Trưởng phòng đơn hàng', 'customer_event': 'Một dòng PO cần xác minh',
            'mechanism': 'Chỉ hỏi lại dòng có dữ liệu không xác định',
            'incumbent': 'Yêu cầu gửi lại cả PO', 'cheap_alternative': 'Điện thoại hỏi lại theo mẫu',
            'difference_hypothesis': 'Số phút chờ trên cùng một tập PO giảm',
            'prior_art_queries': [query],
            'pilot': {**original['trial'], 'kill_criterion': 'Dừng nếu tăng lỗi ở PO thiếu một dòng'},
        }
        collector = Mock()
        collector.collect.side_effect = lambda **kwargs: ([source], []) if query in kwargs['queries'] else ([], [])
        model = Mock()

        def respond(stage, context):
            if stage == 'diverge':
                self.assertNotIn('PRIVATE INTERVIEW WORDS', json.dumps(context))
                self.assertNotIn('Tài khoản thử', json.dumps(context, ensure_ascii=False))
                return {'candidate': candidate if context['lens'] == 'mechanism_transfer' else None}
            if stage == 'differentiate':
                precedent = context['prior_art_by_candidate']['D1'][0]
                return {'assessments': [{
                    'candidate_id': 'D1', 'status': 'testable_difference',
                    'closest_precedent': source['title'], 'comparison': 'Tiền lệ yêu cầu lại cả đơn.',
                    'next_test': 'Thử thời gian xử lý trên cùng tập đơn đủ điều kiện.',
                    'anchors': [{'source_id': precedent['id'], 'quote': source['excerpt']}],
                }]}
            if stage == 'options':
                direction, = context['eligible_directions']
                precedent_id, = direction['precedent_source_ids']
                option = {
                    **original, 'discovery_id': 'D1', 'id': 'O2', 'title': candidate['title'],
                    'capability_ids': [candidate['capability_id']], 'baseline_option': original['trial']['comparator'],
                    'stop_rule': candidate['pilot']['kill_criterion'],
                    'source_ids': original['source_ids'] + [precedent_id],
                }
                return {'options': [original, option]}
            if stage == 'review':
                template = stages['review']['reviews'][0]
                return {'reviews': [{**template, 'option_id': row['id']} for row in context['options']['options']]}
            return deepcopy(stages[stage])

        model.run.side_effect = respond
        run, evidence = run_research(self.case, model, collector, discovery_enabled=True, prior_art_budget=2)
        self.assertEqual(run['discovery']['assessments'][0]['status'], 'testable_difference')
        self.assertEqual(run['recommendation']['status'], 'verify_more')
        self.assertEqual(evidence['prior_art_sources'][0]['url'], source['url'])
        self.assertEqual([row.get('discovery_id') for row in run['stages']['options']['options']], [None, 'D1'])
        self.assertIn('A testable difference exists', render_brief(run, evidence))

    def test_empty_live_retrieval_skips_synthesis_and_preserves_uncertainty(self):
        model = Mock()
        model.run.return_value = self.case['stages']['plan']
        collector = Mock()
        collector.collect.return_value = ([], ['Nguồn không truy cập được.'])
        run, evidence = run_research({'topic': 'Ca chưa có nguồn'}, model, collector)
        self.assertEqual(model.run.call_count, 1)
        self.assertEqual(run['recommendation']['reason'], 'no_candidate')
        self.assertEqual(evidence, {'technical_sources': [], 'business_sources': []})

    def test_seed_filename_cannot_promote_claim_to_code_inspected(self):
        self.case['technical_sources'][0]['url'] = 'https://example.com/marketing.py'
        self.case['technical_sources'][0]['kind'] = 'code'
        self.case['stages']['technology']['capabilities'][0]['verification'] = 'code_inspected'
        run, _ = run_demo(self.case)
        self.assertEqual(run['stages']['technology']['capabilities'][0]['verification'], 'reported')

    def test_transient_provider_failure_is_retried_once(self):
        model = Mock()
        model.run.side_effect = [ModelError('Rate limited', retryable=True), self.case['stages']['plan']]
        collector = Mock()
        collector.collect.return_value = ([], [])
        run, _ = run_research({'topic': 'Ca không có tài liệu'}, model, collector)
        self.assertEqual(model.run.call_count, 2)
        self.assertEqual(run['recommendation']['reason'], 'no_candidate')

    def test_challenge_uses_fresh_sources_and_preserves_initial_review(self):
        stages = self.case['stages']
        fresh = {
            'title': 'Tài liệu chức năng mua sẵn', 'url': 'https://example.com/incumbent',
            'excerpt': 'Công cụ sẵn có hỗ trợ cấu hình đơn vị và xử lý nhiều phiên bản cùng mã PO.',
            'kind': 'market', 'date': '', 'provenance': 'Nguồn giả lập cho kiểm thử.',
        }
        collector = Mock()
        collector.collect.side_effect = [([], []), ([], []), ([fresh], [])]

        def respond(stage, context):
            value = deepcopy(stages[stage])
            if 'challenge_source_ids' in context:
                source_id = context['challenge_source_ids'][0]
                row = value['reviews'][0]
                row['source_ids'].append(source_id)
                row['gates']['advantage'] = 'failed'
                row['grounding'] = [{
                    'gate': 'advantage', 'source_id': source_id,
                    'quote': fresh['excerpt'], 'effect': 'contradicts',
                }]
            return value

        model = Mock()
        model.run.side_effect = respond
        run, evidence = run_research(self.case, model, collector, challenge_budget=2)
        challenge = run['challenge']
        self.assertEqual(challenge['status'], 'revised')
        self.assertEqual(challenge['initial_review']['reviews'][0]['gates']['advantage'], 'unknown')
        self.assertEqual(challenge['reviewer_gate_changes'][0]['gate'], 'advantage')
        self.assertEqual(run['recommendation']['gates']['advantage'], 'unknown')
        self.assertEqual(evidence['challenge_sources'][0]['url'], fresh['url'])
        self.assertIn(self.case['business_sources'][0]['url'], collector.collect.call_args.kwargs['exclude_urls'])

    def test_output_directory_is_complete_and_not_overwritten(self):
        run, evidence = run_demo(self.case)
        with TemporaryDirectory() as temporary:
            target = Path(temporary) / 'demo'
            write_outputs(target, run, evidence)
            self.assertEqual(
                set(path.name for path in target.iterdir()),
                {'run.json', 'evidence.json', 'solution-brief.md'},
            )
            before = (target / 'solution-brief.md').read_bytes()
            with self.assertRaises(FileExistsError):
                write_outputs(target, run, evidence)
            self.assertEqual((target / 'solution-brief.md').read_bytes(), before)
