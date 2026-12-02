"""Determine the verdict from scoped, traceable evidence."""

import hashlib
import json


GATES = ('owner', 'data', 'baseline', 'rights', 'advantage')
_PRIORITY = {'pilot': 0, 'verify_more': 1, 'stop': 2}


def proposal_fingerprint(option, problem, customer_scope=''):
    scope = {key: problem[key] for key in ('id', 'segment', 'buyer', 'operator', 'pain')}
    payload = json.dumps({
        'option': option, 'problem_scope': scope, 'customer_scope': customer_scope,
    }, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()


def contains_quote(excerpt, quote):
    normalized = ' '.join(quote.split())
    return len(normalized) >= 20 and normalized in ' '.join(excerpt.split())


def _gate_result(gate, review, attestation, policy_ids):
    anchors = [anchor for anchor in review.get('grounding', []) if anchor['gate'] == gate]
    supports = [anchor for anchor in anchors if anchor['effect'] == 'supports']
    contradicts = [anchor for anchor in anchors if anchor['effect'] == 'contradicts']
    if attestation and attestation['state'] == 'failed':
        return 'failed', 'A matching attestation confirms that this proposal failed.', anchors
    if supports and contradicts:
        return 'unknown', 'Source excerpts point in both directions. Resolve the conflict.', anchors
    proposed = review['gates'][gate]
    if proposed == 'failed' and any(anchor['source_id'] in policy_ids for anchor in contradicts):
        return 'failed', 'A source excerpt documents a constraint for this case.', anchors
    if proposed == 'confirmed' and supports and attestation and attestation['state'] == 'confirmed':
        return 'confirmed', 'A source excerpt and an attestation match this proposal version.', anchors
    if proposed != 'unknown':
        return 'unknown', 'The model assessment does not provide enough evidence to resolve this condition.', anchors
    return 'unknown', 'This condition requires verification.', anchors


def evaluate(options, reviews, problems, sources, attestations=(), *, customer_scope=''):
    """Resolve attestations by fingerprint, never by case-wide flags."""
    by_option = {review['option_id']: review for review in reviews}
    by_problem = {problem['id']: problem for problem in problems}
    scoped = {(item['proposal_sha256'], item['gate']): item for item in attestations}
    decisions = []
    for option in options:
        review = by_option[option['id']]
        problem = by_problem[option['problem_id']]
        scope = proposal_fingerprint(option, problem, customer_scope)
        policy_ids = {
            source_id for source_id in problem['source_ids']
            if sources[source_id]['kind'] == 'constraint'
        }
        gates = {}
        basis = {}
        for gate in GATES:
            attestation = scoped.get((scope, gate))
            state, note, anchors = _gate_result(gate, review, attestation, policy_ids)
            gates[gate] = state
            basis[gate] = {'reviewer_state': review['gates'][gate], 'note': note, 'anchors': anchors}
            if attestation:
                basis[gate]['attestation'] = attestation
        if 'failed' in gates.values():
            status = 'stop'
        elif 'unknown' in gates.values() or 'trial' not in option:
            status = 'verify_more'
        else:
            status = 'pilot'
        decisions.append({
            'option_id': option['id'], 'proposal_sha256': scope, 'status': status,
            'gates': gates, 'gate_basis': basis, 'trial_defined': 'trial' in option,
        })
    return sorted(decisions, key=_rank)


def _rank(row):
    return _PRIORITY[row['status']], -sum(state == 'confirmed' for state in row['gates'].values())


def choose(decisions):
    if not decisions:
        return {'option_id': None, 'status': 'verify_more', 'reason': 'no_candidate', 'candidate_ids': []}
    first = decisions[0]
    if first['status'] == 'stop':
        return {'option_id': None, 'status': 'stop', 'reason': 'all_stopped', 'candidate_ids': []}
    tied = [row['option_id'] for row in decisions if _rank(row) == _rank(first)]
    if len(tied) > 1:
        return {'option_id': None, 'status': 'verify_more', 'reason': 'tie', 'candidate_ids': tied}
    return {**first, 'reason': 'highest_ranked', 'candidate_ids': tied}
