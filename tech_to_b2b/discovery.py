"""Generate independent hypotheses, then compare each with its own search results."""

from copy import deepcopy
import re
from time import sleep

from .contracts import TRIAL_SCHEMA, ValidationError, _check, validate_source
from .model import ModelError


LENSES = ('mechanism_transfer', 'inverse_signal', 'waste_or_constraint')
VERDICTS = ('undecided', 'incumbent_match', 'testable_difference')

_CANDIDATE = {
    'title': str, 'capability_id': str, 'problem_id': str, 'buyer': str,
    'customer_event': str, 'mechanism': str, 'incumbent': str, 'cheap_alternative': str,
    'difference_hypothesis': str, 'prior_art_queries': [str],
    'pilot': {**TRIAL_SCHEMA, 'kill_criterion': str},
}
DIVERGE_SCHEMA = {'candidate': _CANDIDATE}  # A single null candidate is also accepted.
DIFFERENTIATE_SCHEMA = {'assessments': [{
    'candidate_id': str, 'status': VERDICTS, 'closest_precedent': str,
    'comparison': str, 'next_test': str, 'anchors': [{'source_id': str, 'quote': str}],
}]}
_PRIVATE_QUERY_PARTS = re.compile(r'://|\S+@\S+|[\x00-\x1f\x7f]')


def _key(text):
    return ' '.join(text.casefold().split())


def _model_stage(model, name, payload, validate):
    """Allow one local repair or transient retry without rerunning any search."""
    feedback = {}
    for attempt in range(2):
        try:
            raw = model.run(name, deepcopy({**payload, **feedback}))
        except ModelError as error:
            if not error.retryable or attempt:
                raise
            sleep(0.5)
            continue
        try:
            return validate(raw)
        except ValidationError as error:
            if attempt:
                raise ValidationError(f'{name}: output is still invalid after one correction. {error}') from error
            feedback = {'validation_feedback': str(error)}


def _validate_candidate(proposal, capabilities, problems):
    if proposal == {'candidate': None}:
        return None
    _check(proposal, DIVERGE_SCHEMA, 'diverge')
    candidate = proposal['candidate']
    if candidate['capability_id'] not in capabilities or candidate['problem_id'] not in problems:
        raise ValidationError('diverge: capability_id or problem_id is not present in the input')
    queries = candidate['prior_art_queries']
    if not 1 <= len(queries) <= 2 or len(set(map(_key, queries))) != len(queries):
        raise ValidationError('diverge.prior_art_queries: expected one or two distinct queries')
    for query in queries:
        if len(query) > 300 or _PRIVATE_QUERY_PARTS.search(query):
            raise ValidationError('diverge.prior_art_queries: expected public search terms of at most 300 characters')
    return deepcopy(candidate)


def _generate(model, context, capabilities, problems, discovery):
    seen = set()
    for index, lens in enumerate(LENSES, 1):
        # Each lens sees the same evidence, with no access to other proposals.
        candidate = _model_stage(
            model, 'diverge', {'context': context, 'lens': lens},
            lambda proposed: _validate_candidate(proposed, capabilities, problems),
        )
        if candidate is None:
            discovery['skipped_lenses'].append({'lens': lens, 'reason': 'abstained'})
            continue
        signature = (_key(candidate['mechanism']), _key(candidate['customer_event']))
        if signature in seen:
            discovery['skipped_lenses'].append({'lens': lens, 'reason': 'duplicate'})
            continue
        seen.add(signature)
        discovery['candidates'].append({'id': f'D{index}', 'lens': lens, **candidate})


def _collect(candidates, collect_prior_art, limit):
    searches, warnings = [], []
    catalog, by_candidate = {}, {}
    for candidate in candidates:
        candidate_id = candidate['id']
        queries = candidate['prior_art_queries']
        found = []
        status = 'not_searched'
        if collect_prior_art is not None and limit:
            found, notes = collect_prior_art(list(queries), limit)
            if len(found) > limit:
                raise ValidationError('prior_art: the number of sources exceeds the per-hypothesis budget')
            warnings.extend(f'{candidate_id}: {note}' for note in notes)
            status = 'sources_found' if found else 'no_results'
        scoped = {}
        for source in found:
            validate_source(source, 'prior_art.source')
            if not source['url'] or source['kind'] == 'customer':
                raise ValidationError('prior_art.source: public material is required for comparison')
            source_id = source['id']
            if source_id in catalog and source != catalog[source_id]:
                raise ValidationError(f'prior_art.source: ID {source_id} must refer to only one document')
            catalog[source_id] = source
            scoped[source_id] = source
        by_candidate[candidate_id] = scoped
        searches.append({
            'candidate_id': candidate_id, 'queries': list(queries),
            'status': status, 'source_ids': list(scoped),
        })
    return searches, by_candidate, list(catalog.values()), warnings


def _original(source):
    return not source['provenance'].casefold().startswith('tavily search excerpt')


def _gap_assessment(candidate):
    return {
        'candidate_id': candidate['id'], 'status': 'undecided', 'anchors': [],
        'closest_precedent': 'No precedent with a source excerpt has been identified.',
        'comparison': 'No excerpt from an original source is available to compare the current mechanism.',
        'next_test': f'Review documentation for the existing solution, then test the same cases against {candidate["pilot"]["comparator"]}.',
    }


def _validate_assessments(proposal, candidates, scoped):
    _check(proposal, DIFFERENTIATE_SCHEMA, 'differentiate')
    judgments = proposal['assessments']
    by_id = {row['candidate_id']: row for row in judgments}
    if len(judgments) != len(by_id) or by_id.keys() != scoped.keys():
        raise ValidationError('differentiate: each hypothesis must be evaluated exactly once')

    assessments = {}
    for candidate in candidates:
        candidate_id = candidate['id']
        row = deepcopy(by_id[candidate_id])
        original = False
        for anchor in row['anchors']:
            source = scoped[candidate_id].get(anchor['source_id'])
            quote = anchor['quote']
            if source is None or len(quote.strip()) < 20 or quote not in source['excerpt']:
                raise ValidationError(f'differentiate.{candidate_id}.quote: expected a verbatim quote from a source for the hypothesis')
            if _original(source):
                original = True
        if row['status'] != 'undecided' and not original:
            raise ValidationError(f'differentiate.{candidate_id}.anchors: an excerpt from an original source is required for comparison')
        if not row['anchors']:
            row = {**_gap_assessment(candidate), 'next_test': row['next_test']}
        assessments[candidate_id] = row
    return assessments


def _assess(model, candidates, scoped):
    eligible = [row for row in candidates if any(_original(source) for source in scoped[row['id']].values())]
    judgments = {}
    if eligible:
        grouped = {row['id']: scoped[row['id']] for row in eligible}
        payload = {
            'candidates': eligible,
            'prior_art_by_candidate': {key: list(group.values()) for key, group in grouped.items()},
        }
        judgments = _model_stage(
            model, 'differentiate', payload,
            lambda proposal: _validate_assessments(proposal, eligible, grouped),
        )
    return [judgments[row['id']] if row['id'] in judgments else _gap_assessment(row) for row in candidates]


def run_discovery(model, context, collect_prior_art, *, per_candidate_limit=1):
    """Return (discovery, new sources, warnings) using a public-only research context.

    context contains public technology.capabilities and business.problems with IDs.
    The caller must exclude private material and summaries based on it because terms
    proposed from this context can become public searches. collect_prior_art takes
    (queries, limit) and returns (assigned source records, warnings). Pass None
    or a limit of zero to skip public retrieval. Search logs store queries sent to
    the collector (or planned when disabled); the collector may fill its limit early.
    Raises ValidationError or the model's ModelError on malformed or failed stages.
    """
    if type(per_candidate_limit) is not int or not 0 <= per_candidate_limit <= 2:
        raise ValidationError('per_candidate_limit: expected an integer from 0 to 2')
    discovery = {
        'status': 'insufficient_context', 'candidates': [], 'skipped_lenses': [],
        'assessments': [], 'searches': [],
    }
    capabilities = {row['id'] for row in context.get('technology', {}).get('capabilities', [])}
    problems = {row['id'] for row in context.get('business', {}).get('problems', [])}
    if not capabilities or not problems:
        return discovery, [], []
    _generate(model, context, capabilities, problems, discovery)
    candidates = discovery['candidates']
    if not candidates:
        discovery['status'] = 'no_candidates'
        return discovery, [], []
    searches, scoped, sources, warnings = _collect(candidates, collect_prior_art, per_candidate_limit)
    discovery.update(status='completed', searches=searches, assessments=_assess(model, candidates, scoped))
    return discovery, sources, warnings
