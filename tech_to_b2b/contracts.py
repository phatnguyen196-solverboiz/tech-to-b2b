"""Validate the shape and evidence links of research inputs and stage outputs."""

import math
import re
from urllib.parse import urlsplit

from .decision import GATES, contains_quote


class ValidationError(ValueError):
    """An input or model output cannot be used by the workflow."""


STAGES = ('plan', 'technology', 'business', 'options', 'review')
SOURCE_KINDS = ('code', 'paper', 'market', 'customer', 'constraint', 'docs', 'other')
ID_PATTERN = re.compile(r'[A-Za-z][A-Za-z0-9_-]{0,31}\Z')

SCHEMAS = {
    'plan': {
        'research_question': str, 'scope': str, 'tech_queries': [str],
        'business_queries': [str], 'stop_conditions': [str],
    },
    'technology': {
        'capabilities': [{
            'id': str, 'name': str, 'mechanism': str, 'inputs': [str], 'outputs': [str],
            'preconditions': [str], 'failure_modes': [str], 'reuse_mode': ('reuse', 'transfer'),
            'license_notes': str, 'source_ids': [str],
            'verification': ('reported', 'code_inspected'),
        }],
        'unknowns': [str],
    },
    'business': {
        'problems': [{
            'id': str, 'segment': str, 'buyer': str, 'operator': str,
            'current_workflow': [str], 'pain': str, 'data_available': [str], 'baseline': str,
            'alternatives': [str], 'source_ids': [str], 'customer_confirmed': bool, 'unknowns': [str],
        }],
        'unknowns': [str],
    },
    'options': {
        'options': [{
            'id': str, 'title': str, 'capability_ids': [str], 'problem_id': str,
            'business_change': str, 'workflow': [str], 'exceptions': [str], 'integration': str,
            'baseline_option': str, 'kpis': [str], 'pilot': str, 'stop_rule': str,
            'cost_assumptions': [str], 'source_ids': [str],
        }],
    },
    'review': {
        'reviews': [{
            'option_id': str, 'strongest_counterargument': str, 'unknowns': [str],
            'next_test': str, 'source_ids': [str], 'reasons': [str],
            'gates': {gate: ('confirmed', 'unknown', 'failed') for gate in GATES},
            'grounding': [{'gate': GATES, 'source_id': str, 'quote': str, 'effect': ('supports', 'contradicts')}],
        }],
    },
}

SOURCE_SCHEMA = {
    'id': str, 'title': str, 'url': str, 'excerpt': str, 'kind': SOURCE_KINDS,
    'date': str, 'provenance': str,
}

TRIAL_SCHEMA = {
    'population': str, 'comparator': str, 'measurement': str, 'unit': str,
    'direction': ('at_least', 'at_most'), 'threshold': float,
}


def _check(value, spec, path):
    if spec is str:
        if not isinstance(value, str) or not value.strip() or len(value) > 16_000:
            raise ValidationError(f'{path}: expected a nonempty string of at most 16,000 characters')
    elif spec is bool:
        if type(value) is not bool:
            raise ValidationError(f'{path}: expected true or false')
    elif spec is float:
        if type(value) not in (int, float) or not -1e100 <= value <= 1e100 or not math.isfinite(value):
            raise ValidationError(f'{path}: expected a finite number')
    elif isinstance(spec, tuple):
        if value not in spec:
            raise ValidationError(f'{path}: expected one of {", ".join(spec)}')
    elif isinstance(spec, list):
        if not isinstance(value, list) or len(value) > 50:
            raise ValidationError(f'{path}: expected a list of at most 50 items')
        for index, item in enumerate(value):
            _check(item, spec[0], f'{path}[{index}]')
    else:
        if not isinstance(value, dict):
            raise ValidationError(f'{path}: expected a JSON object')
        missing = spec.keys() - value.keys()
        extra = value.keys() - spec.keys()
        if missing or extra:
            raise ValidationError(f'{path}: missing {sorted(missing)}, unexpected {sorted(extra)}')
        for key, child in spec.items():
            _check(value[key], child, f'{path}.{key}')


def _identifier(value, path):
    if not ID_PATTERN.fullmatch(value):
        raise ValidationError(f'{path}: ID must start with a letter and contain at most 32 ASCII characters')


def _unique(values, path):
    if len(set(values)) != len(values):
        raise ValidationError(f'{path}: duplicate ID')


def _references(values, allowed, path, *, required=False):
    if required and not values:
        raise ValidationError(f'{path}: at least one reference is required')
    _unique(values, path)
    invalid = set(values) - set(allowed)
    if invalid:
        raise ValidationError(f'{path}: IDs not present in the input: {sorted(invalid)}')


def validate_url(url, path):
    """Accept link-shaped public URLs. Network safety is enforced by the collector."""
    _check(url, str, path)
    try:
        parts = urlsplit(url)
        valid = parts.scheme in ('http', 'https') and parts.hostname and parts.username is None
        valid = valid and parts.password is None and not any(char.isspace() for char in url)
        _ = parts.port
    except ValueError:
        valid = False
    if not valid or len(url) > 2_048:
        raise ValidationError(f'{path}: expected an HTTP or HTTPS URL without login credentials')


def validate_source(source, path):
    if not isinstance(source, dict) or not isinstance(source.get('date'), str):
        raise ValidationError(f'{path}: expected a source object with a string date field')
    local = source.get('kind') in ('customer', 'constraint') and source.get('url') == ''
    checked = {**source, 'date': source['date'] or 'unknown'}
    if local:
        checked['url'] = 'local record'
    _check(checked, SOURCE_SCHEMA, path)
    _identifier(source['id'], f'{path}.id')
    if not local:
        validate_url(source['url'], f'{path}.url')


def _check_anchor(item, sources, path):
    if item['source_id'] not in sources:
        raise ValidationError(f'{path}.source_id: source not present in this run')
    if not contains_quote(sources[item['source_id']]['excerpt'], item['quote']):
        raise ValidationError(f'{path}.quote: expected a quote from a saved source, at least 20 characters long')


def validate_stage(stage, value, *, source_ids=(), capabilities=(), problems=(), options=(), sources=None):
    if stage == 'review' and isinstance(value, dict) and isinstance(value.get('reviews'), list):
        value = {**value, 'reviews': [
            {'grounding': [], **row} if isinstance(row, dict) else row for row in value['reviews']
        ]}
    checked = value
    if stage == 'options' and isinstance(value, dict) and isinstance(value.get('options'), list):
        checked = {**value, 'options': [
            {key: field for key, field in row.items() if key not in ('trial', 'discovery_id')}
            if isinstance(row, dict) else row
            for row in value['options']
        ]}
    _check(checked, SCHEMAS[stage], stage)
    groups = {
        'technology': ('capabilities', 'id'), 'business': ('problems', 'id'),
        'options': ('options', 'id'), 'review': ('reviews', 'option_id'),
    }
    if stage == 'plan':
        return value
    group, identifier = groups[stage]
    rows = value[group]
    capabilities_by_id = {item['id']: item for item in capabilities}
    problems_by_id = {item['id']: item for item in problems}
    _unique([row[identifier] for row in rows], group)
    for index, row in enumerate(rows):
        path = f'{stage}.{group}[{index}]'
        _identifier(row[identifier], f'{path}.{identifier}')
        _references(row['source_ids'], source_ids, f'{path}.source_ids', required=stage != 'review')
        if stage == 'options':
            if 'discovery_id' in row:
                _check(row['discovery_id'], ('D1', 'D2', 'D3'), f'{path}.discovery_id')
            if 'trial' in row:
                _check(row['trial'], TRIAL_SCHEMA, f'{path}.trial')
            _references(row['capability_ids'], capabilities_by_id, f'{path}.capability_ids', required=True)
            _references([row['problem_id']], problems_by_id, f'{path}.problem_id')
            cited = set(row['source_ids'])
            linked = [capabilities_by_id[key] for key in row['capability_ids']]
            linked.append(problems_by_id[row['problem_id']])
            for item in linked:
                if not cited.intersection(item['source_ids']):
                    raise ValidationError(f'{path}.source_ids: missing source for record {item["id"]}')
            for field in ('workflow', 'exceptions', 'kpis'):
                if not row[field]:
                    raise ValidationError(f'{path}.{field}: at least one item is required')
        if stage == 'review':
            for anchor_index, anchor in enumerate(row['grounding']):
                anchor_path = f'{path}.grounding[{anchor_index}]'
                _references([anchor['source_id']], row['source_ids'], f'{anchor_path}.source_id')
                _check_anchor(anchor, sources or {}, anchor_path)
    if stage == 'review':
        reviewed = {row['option_id'] for row in rows}
        if reviewed != set(options):
            raise ValidationError('review.reviews: each proposal must be reviewed exactly once')
    return value


def validate_case(case, *, require_stages=False):
    if not isinstance(case, dict):
        raise ValidationError('case: expected a JSON object')
    fields = {
        'topic', 'industry', 'market', 'technical_sources', 'business_sources',
        'customer_inputs', 'customer_notes', 'customer_scope', 'customer_attestations', 'stages',
    }
    if extras := case.keys() - fields:
        raise ValidationError(f'case: unsupported fields {sorted(extras)}')
    _check(case.get('topic'), str, 'case.topic')
    for key in ('industry', 'market', 'customer_scope'):
        if key in case:
            _check(case[key], str, f'case.{key}')
    _check(case.get('customer_notes', []), [str], 'case.customer_notes')
    facts = case.get('customer_inputs', {})
    if not isinstance(facts, dict) or facts.keys() - set(GATES):
        raise ValidationError('case.customer_inputs: only owner, data, baseline, rights, and advantage are allowed')
    for key, value in facts.items():
        _check(value, bool, f'case.customer_inputs.{key}')

    by_phase = {}
    catalog = {}
    for key in ('technical_sources', 'business_sources'):
        sources = case.get(key, [])
        if not isinstance(sources, list) or len(sources) > 30:
            raise ValidationError(f'case.{key}: expected a list of at most 30 sources')
        for index, source in enumerate(sources):
            validate_source(source, f'case.{key}[{index}]')
            catalog[source['id']] = source
        by_phase[key] = [source['id'] for source in sources]
    tech_ids = by_phase['technical_sources']
    business_ids = by_phase['business_sources']
    _unique(tech_ids + business_ids, 'case.sources')

    attestations = case.get('customer_attestations', [])
    _check(attestations, [{
        'proposal_sha256': str, 'gate': GATES, 'state': ('confirmed', 'failed'),
        'source_id': str, 'quote': str,
    }], 'case.customer_attestations')
    if attestations and not case.get('customer_scope'):
        raise ValidationError('case.customer_scope: a customer-case ID is required to apply attestations')
    _unique([(item['proposal_sha256'], item['gate']) for item in attestations], 'case.customer_attestations')
    for index, item in enumerate(attestations):
        path = f'case.customer_attestations[{index}]'
        if not re.fullmatch(r'[0-9a-f]{64}', item['proposal_sha256']):
            raise ValidationError(f'{path}.proposal_sha256: use the proposal SHA-256 from run.json')
        _check_anchor(item, catalog, path)
        if item['source_id'] not in business_ids or catalog[item['source_id']]['kind'] != 'customer':
            raise ValidationError(f'{path}.source_id: expected a business source marked as customer')

    if not require_stages and 'stages' not in case:
        return case
    stages = case.get('stages')
    if not isinstance(stages, dict) or set(stages) != set(STAGES):
        raise ValidationError('case.stages: plan, technology, business, options, and review are required')
    validate_stage('plan', stages['plan'])
    technical = validate_stage('technology', stages['technology'], source_ids=tech_ids)
    business = validate_stage('business', stages['business'], source_ids=business_ids)
    options = validate_stage(
        'options', stages['options'], source_ids=tech_ids + business_ids,
        capabilities=technical['capabilities'], problems=business['problems'],
    )
    validate_stage(
        'review', stages['review'], source_ids=tech_ids + business_ids,
        options=[item['id'] for item in options['options']], sources=catalog,
    )
    return case
