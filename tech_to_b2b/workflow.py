"""Run the two research tracks, evaluate proposals, and retain the evidence trail."""

from copy import deepcopy
from datetime import datetime, timezone
from pathlib import PurePosixPath
from time import sleep
from urllib.parse import urlsplit

from .challenge import challenge_queries, review_delta
from .contracts import ValidationError, validate_case, validate_source, validate_stage
from .decision import choose, evaluate
from .discovery import run_discovery
from .model import ModelError


CODE_EXTENSIONS = {
    '.c', '.cc', '.cpp', '.cs', '.go', '.java', '.js', '.jl', '.kt', '.mjs', '.py',
    '.r', '.rs', '.scala', '.sql', '.ts', '.tsx',
}


def _ids(items):
    return [item['id'] for item in items]


def _source_backing(technology, business, technical_sources, business_sources, retrieved_ids):
    code_ids = {
        source['id'] for source in technical_sources
        if source['kind'] == 'code' and source['id'] in retrieved_ids
        and PurePosixPath(urlsplit(source['url']).path).suffix.lower() in CODE_EXTENSIONS
        and source['provenance'].startswith('GitHub REST file pinned to ')
    }
    customer_ids = {source['id'] for source in business_sources if source['kind'] == 'customer'}
    for capability in technology['capabilities']:
        if not code_ids.intersection(capability['source_ids']):
            capability['verification'] = 'reported'
    for problem in business['problems']:
        problem['customer_confirmed'] = bool(
            problem['customer_confirmed'] and customer_ids.intersection(problem['source_ids'])
        )


def _result(case, mode, stages, evidence, warnings, *, business_plan=None, retrieved_ids=()):
    _source_backing(
        stages['technology'], stages['business'], evidence['technical_sources'],
        evidence['business_sources'], retrieved_ids,
    )
    catalog = {source['id']: source for group in evidence.values() for source in group}
    attestations = case.get('customer_attestations', [])
    visible_attestations = [item for item in attestations if item['source_id'] in catalog]
    decisions = evaluate(
        stages['options']['options'], stages['review']['reviews'], stages['business']['problems'],
        catalog, visible_attestations, customer_scope=case.get('customer_scope', ''),
    )
    applied = {row['proposal_sha256'] for row in decisions}
    ignored = [item for item in attestations if item not in visible_attestations or item['proposal_sha256'] not in applied]
    if ignored:
        warnings.append(f'{len(ignored)} attestation(s) did not apply because the proposal version differed or the source was missing from the run.')
    run = {
        'schema_version': 2,
        'mode': mode,
        'created_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'input': {key: case.get(key, '') for key in ('topic', 'industry', 'market')},
        'customer_inputs': case.get('customer_inputs', {}),
        'customer_scope': case.get('customer_scope', ''),
        'stages': stages,
        'decisions': decisions,
        'recommendation': choose(decisions),
        'retrieved_source_ids': sorted(set(retrieved_ids).intersection(catalog)),
        'warnings': warnings,
    }
    if business_plan is not None:
        run['business_search_plan'] = business_plan
    return run, evidence


def run_saved_case(case, *, mode='assess'):
    case = deepcopy(validate_case(case, require_stages=True))
    evidence = {key: case.get(key, []) for key in ('technical_sources', 'business_sources')}
    return _result(case, mode, case['stages'], evidence, [])


def run_demo(case):
    return run_saved_case(case, mode='demo')


def _stage(model, name, context, *, check=None, **validation):
    last_error = None
    for attempt in range(2):
        extra = {'validation_feedback': str(last_error)} if last_error else {}
        try:
            candidate = model.run(name, {**context, **extra})
        except ModelError as error:
            if not error.retryable or attempt:
                raise
            sleep(0.5)
            continue
        try:
            checked = validate_stage(name, candidate, **validation)
            if check is not None:
                check(checked)
            return checked
        except ValidationError as error:
            last_error = error
    raise ValidationError(f'The model output is still invalid after one correction. {last_error}')


class _EvidenceBook:
    def __init__(self, reserved_ids):
        self.reserved_ids = set(reserved_ids)
        self.next_number = 1
        self.retrieved_ids = set()

    def _next_id(self):
        while True:
            source_id = f'S{self.next_number:03}'
            self.next_number += 1
            if source_id not in self.reserved_ids:
                self.reserved_ids.add(source_id)
                return source_id

    def collect(self, collector, *, phase, queries, urls, seeds, limit, exclude_urls=()):
        warnings = []
        if len(seeds) > limit:
            warnings.append(f'{phase}: using only the first {limit} sources in the case.')
        sources = list(seeds[:limit])
        if len(sources) == limit:
            if urls:
                warnings.append(f'{phase}: the source limit was reached before reading the additional URLs.')
            return sources, warnings
        new_sources, notes = collector.collect(
            phase=phase, queries=queries, urls=urls, limit=limit - len(sources),
            exclude_urls=tuple(exclude_urls) + tuple(source['url'] for source in sources if source['url']),
        )
        warnings.extend(f'{phase}: {note}' for note in notes)
        urls_seen = {source['url'] for source in sources}
        for source in new_sources:
            if len(sources) == limit:
                break
            if source['url'] in urls_seen:
                continue
            source = {**source, 'id': self._next_id()}
            try:
                validate_source(source, f'{phase}.source')
            except ValidationError as error:
                warnings.append(str(error))
                continue
            urls_seen.add(source['url'])
            sources.append(source)
            self.retrieved_ids.add(source['id'])
        if not sources:
            warnings.append(f'{phase}: no usable sources.')
        return sources, warnings


def _public_source(source):
    return source['url'] and source['kind'] not in {'customer', 'constraint'}


def _public_profiles(rows, sources):
    """Keep IDs aligned without passing summaries potentially based on private notes."""
    public = {source['id']: source for source in sources if _public_source(source)}
    profiles = []
    for row in rows:
        excerpts = [public[key] for key in row['source_ids'] if key in public]
        if excerpts:
            profiles.append({'id': row['id'], 'public_evidence': excerpts})
    return profiles


def _check_directions(options, eligible):
    selected = set()
    for option in options['options']:
        if 'discovery_id' not in option:
            continue
        key = option['discovery_id']
        candidate = eligible.get(key)
        if candidate is None or key in selected:
            raise ValidationError('options.discovery_id: expected an unused hypothesis that passed the prior-art review')
        selected.add(key)
        trial = {name: value for name, value in candidate['pilot'].items() if name != 'kill_criterion'}
        if (
            option['title'] != candidate['title'] or option['capability_ids'] != [candidate['capability_id']]
            or option['problem_id'] != candidate['problem_id'] or option.get('trial') != trial
            or option['stop_rule'] != candidate['pilot']['kill_criterion']
            or option['baseline_option'] != trial['comparator']
            or not set(candidate['precedent_source_ids']).intersection(option['source_ids'])
        ):
            raise ValidationError(f'options.discovery_id: retain the evidence, scope, and test for {key}')
    if selected and len(selected) == len(options['options']):
        raise ValidationError('options: retain at least one conventional proposal for comparison')


def run_research(
    case, model, collector, *, tech_urls=(), business_urls=(), max_sources=6, challenge_budget=0,
    discovery_enabled=False, prior_art_budget=0,
):
    validate_case(case)
    public_context = {
        **{key: case.get(key, '') for key in ('topic', 'industry', 'market')},
        'language': 'en',
    }
    context = {
        **public_context,
        'customer_facts': case.get('customer_inputs', {}),
        'customer_notes': case.get('customer_notes', []),
    }
    tech_seeds = case.get('technical_sources', [])
    business_seeds = case.get('business_sources', [])
    book = _EvidenceBook(_ids(tech_seeds) + _ids(business_seeds))

    plan = _stage(model, 'plan', {**public_context, 'phase': 'initial'})
    tech, tech_warnings = book.collect(
        collector, phase='technology', queries=plan['tech_queries'], urls=list(tech_urls),
        seeds=tech_seeds, limit=max_sources,
    )
    technical = {'capabilities': [], 'unknowns': ['No technical sources were retrieved in this research run.']}
    focused_plan = plan
    if tech:
        technical = _stage(model, 'technology', {**public_context, 'plan': plan, 'sources': tech}, source_ids=_ids(tech))
        public_technical = technical
        if not all(map(_public_source, tech)):
            public_technical = {'capabilities': _public_profiles(technical['capabilities'], tech)}
        focused_plan = _stage(model, 'plan', {
            **public_context, 'phase': 'business_focus', 'plan': plan, 'technology': public_technical,
        })
    business_sources, business_warnings = book.collect(
        collector, phase='business', queries=focused_plan['business_queries'], urls=list(business_urls),
        seeds=business_seeds, limit=max_sources,
    )
    business = {'problems': [], 'unknowns': ['No business sources were retrieved in this research run.']}
    if business_sources:
        business = _stage(model, 'business', {
            **context, 'plan': focused_plan, 'technology': technical, 'sources': business_sources,
        }, source_ids=_ids(business_sources))
    _source_backing(technical, business, tech, business_sources, book.retrieved_ids)

    warnings = tech_warnings + business_warnings
    evidence = {'technical_sources': tech, 'business_sources': business_sources}
    all_sources = tech + business_sources
    handoff = {**context, 'plan': focused_plan, 'technology': technical, 'business': business, 'sources': all_sources}
    discovery = None
    eligible = {}
    if discovery_enabled:
        discovery_context = {
            **public_context,
            'technology': {'capabilities': _public_profiles(technical['capabilities'], tech)},
            'business': {'problems': _public_profiles(business['problems'], business_sources)},
        }

        def collect_prior_art(queries, limit):
            if len(queries) == 1 or limit == 1:
                return book.collect(collector, phase='business', queries=queries, urls=[], seeds=[], limit=limit)
            sources, notes = book.collect(
                collector, phase='business', queries=queries[:1], urls=[], seeds=[], limit=1,
            )
            return_sources, more_notes = book.collect(
                collector, phase='business', queries=queries[1:], urls=[], seeds=sources, limit=limit,
            )
            return return_sources, notes + more_notes

        try:
            discovery, prior_art, notes = run_discovery(
                model, discovery_context, collect_prior_art, per_candidate_limit=prior_art_budget,
            )
        except (ModelError, ValidationError) as error:
            discovery = {'status': 'failed', 'candidates': [], 'assessments': [], 'searches': [], 'skipped_lenses': []}
            warnings.append(f'The discovery stage did not finish. {error}')
        else:
            warnings.extend(notes)
            if prior_art:
                evidence['prior_art_sources'] = prior_art
                all_sources = all_sources + prior_art
            assessments = {row['candidate_id']: row for row in discovery['assessments']}
            for candidate in discovery['candidates']:
                row = assessments[candidate['id']]
                if row['status'] == 'testable_difference':
                    eligible[candidate['id']] = {
                        **candidate, 'comparison': row['comparison'],
                        'precedent_source_ids': list(dict.fromkeys(anchor['source_id'] for anchor in row['anchors'])),
                    }
        handoff.update(sources=all_sources, eligible_directions=list(eligible.values()))
    if technical['capabilities'] and business['problems']:
        options = _stage(
            model, 'options', handoff, source_ids=_ids(all_sources),
            check=lambda found: _check_directions(found, eligible),
            capabilities=technical['capabilities'], problems=business['problems'],
        )
    else:
        options = {'options': []}
    if options['options']:
        review = _stage(
            model, 'review', {**handoff, 'options': options}, source_ids=_ids(all_sources),
            options=_ids(options['options']), sources={source['id']: source for source in all_sources},
        )
    else:
        review = {'reviews': []}
    challenge = {'status': 'disabled', 'queries': [], 'source_ids': [], 'reviewer_gate_changes': []}
    if challenge_budget:
        queries = challenge_queries(focused_plan['business_queries']) if options['options'] else []
        challenge.update(status='no_queries', queries=queries)
        if queries:
            counter_sources, challenge_warnings = book.collect(
                collector, phase='business', queries=queries, urls=[], seeds=[], limit=challenge_budget,
                exclude_urls=tuple(source['url'] for source in all_sources if source['url']),
            )
            warnings.extend(f'Additional review: {note}' for note in challenge_warnings)
            challenge.update(status='no_new_sources', source_ids=_ids(counter_sources))
            if counter_sources:
                evidence['challenge_sources'] = counter_sources
                reviewed_sources = all_sources + counter_sources
                challenge['initial_review'] = review
                try:
                    revised = _stage(model, 'review', {
                        **handoff, 'options': options, 'sources': reviewed_sources,
                        'initial_review': review, 'challenge_source_ids': _ids(counter_sources),
                    }, source_ids=_ids(reviewed_sources), options=_ids(options['options']),
                        sources={source['id']: source for source in reviewed_sources})
                except (ModelError, ValidationError) as error:
                    challenge['status'] = 'review_failed'
                    warnings.append(f'The additional review did not update the assessment. {error}')
                else:
                    challenge.update(status='revised', reviewer_gate_changes=review_delta(review, revised))
                    review = revised
    stages = {'plan': plan, 'technology': technical, 'business': business, 'options': options, 'review': review}
    run, evidence = _result(
        case, 'research', stages, evidence, warnings,
        business_plan=focused_plan, retrieved_ids=book.retrieved_ids,
    )
    run['challenge'] = challenge
    if discovery is not None:
        run['discovery'] = discovery
    return run, evidence
