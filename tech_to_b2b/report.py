"""Render a source-linked decision brief in English and write run artifacts."""

import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.parse import quote


LABELS = {'pilot': 'Recommend a pilot', 'verify_more': 'Verify further', 'stop': 'Stop pursuing this option'}
GATE_LABELS = {
    'owner': 'Owner', 'data': 'Test data', 'baseline': 'Baseline',
    'rights': 'Usage rights', 'advantage': 'Advantage over the current option',
}
GATE_VALUES = {'confirmed': 'Confirmed', 'unknown': 'Needs verification', 'failed': 'Failed'}
LENS_LABELS = {
    'mechanism_transfer': 'Transfer a principle from another domain',
    'inverse_signal': 'Infer a hard-to-observe state from an indirect signal',
    'waste_or_constraint': 'Make use of waste or a constraint',
}
DISCOVERY_LABELS = {
    'incumbent_match': 'A precedent uses the same mechanism',
    'undecided': 'Insufficient evidence to distinguish',
    'testable_difference': 'A testable difference exists',
}


def _text(value):
    value = ' '.join(value.split())
    value = ''.join(char for char in value if char >= ' ')
    return re.sub(r'([\\`*_\[\]{}<>|])', r'\\\1', value)


def _url(value):
    return quote(value, safe=':/?&=+#%@!$,;~')


def _refs(ids, sources):
    return ' '.join(
        f'[{source_id}]({_url(sources[source_id]["url"])})' if sources[source_id]['url'] else f'`{source_id}`'
        for source_id in ids
    )


def _bullet(label, text, refs=''):
    return f'- **{label}** — {_text(text)}' + (f' {refs}' if refs else '')


def _items(values):
    return ' · '.join(values) if values else 'No data available.'


def _no_discovery_options(discovery, sources):
    if discovery['status'] == 'failed':
        return 'Discovery encountered an error, and no option has enough evidence. See the limitations at the end of the brief.'
    if discovery['status'] == 'insufficient_context':
        return 'Add public information on the technical capability or business problem to form a hypothesis.'
    if discovery['status'] == 'no_candidates':
        return 'The approaches explored did not produce a hypothesis linking a mechanism to a buyer’s decision.'
    judgments = discovery['assessments']
    if all(row['status'] == 'incumbent_match' for row in judgments):
        return 'Every hypothesis uses the same mechanism as a cited precedent. Investigate a different business decision.'
    if any(row['status'] == 'testable_difference' for row in judgments):
        return 'A testable difference was identified, but this run did not turn it into a business proposal.'
    searches = discovery['searches']
    if all(row['status'] == 'not_searched' for row in searches):
        return 'Prior art has not been searched for these hypotheses. Compare original sources before choosing a direction.'
    if all(not row['source_ids'] for row in searches):
        return 'The search did not yield a prior-art source. Broaden the search or add documentation on the closest solution.'
    has_original_quote = any(
        not sources[anchor['source_id']]['provenance'].casefold().startswith('tavily search excerpt')
        for row in judgments for anchor in row['anchors']
    )
    if not has_original_quote:
        return 'The search returned results, but original-source excerpts are still needed to compare each hypothesis with its precedent.'
    return 'No hypothesis yet shows a testable difference from the prior art reviewed. See the gaps listed for each hypothesis.'


def _discovery_lines(discovery, sources):
    lines = ['## Hypotheses and closest prior art', '']
    assessments = {row['candidate_id']: row for row in discovery['assessments']}
    for candidate in discovery['candidates']:
        key = candidate['id']
        review = assessments[key]
        trial = candidate['pilot']
        direction = 'at least' if trial['direction'] == 'at_least' else 'at most'
        lines.extend([
            f'### {key} · {_text(candidate["title"])} · {DISCOVERY_LABELS[review["status"]]}', '',
            _bullet('Research lens', LENS_LABELS[candidate['lens']]),
            _bullet('Buyer and decision point', f'{candidate["buyer"]} — {candidate["customer_event"]}'),
            _bullet('Proposed mechanism', candidate['mechanism']),
            _bullet('Hypothesized difference', candidate['difference_hypothesis']),
            _bullet('Existing solution', candidate['incumbent']),
            _bullet('Low-cost alternative', candidate['cheap_alternative']),
            _bullet('Closest precedent', review['closest_precedent']),
            _bullet('Comparison result', review['comparison']),
        ])
        for anchor in review['anchors']:
            source_id = anchor['source_id']
            snippet = sources[source_id]['provenance'].casefold().startswith('tavily search excerpt')
            label = 'Search-result excerpt' if snippet else 'Original-source excerpt'
            lines.append(_bullet(label, f'“{anchor["quote"]}”', _refs([source_id], sources)))
        lines.extend([
            _bullet('Next test', review['next_test']),
            _bullet('Test cases and comparator', f'{trial["population"]} — {trial["comparator"]}'),
            _bullet('Proposed threshold', f'{trial["measurement"]} — {direction} {trial["threshold"]} {trial["unit"]}'),
            _bullet('Rejection criterion', trial['kill_criterion']), '',
        ])
    for row in discovery['skipped_lenses']:
        reason = 'duplicates a previous hypothesis’s mechanism and scenario' if row['reason'] == 'duplicate' else 'no hypothesis proposed'
        lines.append(_bullet('Skipped lens', f'{LENS_LABELS[row["lens"]]} — {reason}.'))
    if discovery['skipped_lenses']:
        lines.append('')
    return lines


def render_brief(run, evidence):
    stages = run['stages']
    options = {option['id']: option for option in stages['options']['options']}
    reviews = {review['option_id']: review for review in stages['review']['reviews']}
    problems = {problem['id']: problem for problem in stages['business']['problems']}
    capabilities = {cap['id']: cap for cap in stages['technology']['capabilities']}
    sources = {
        source['id']: source for group in evidence.values() for source in group
    }
    lead = run['recommendation']
    discovery = run.get('discovery')
    lead_option = options.get(lead['option_id'])
    heading = lead_option['title'] if lead_option else run['input']['topic']
    label = 'Pilot readiness' if discovery else 'Recommended decision'
    lines = [f'# {_text(heading)}', '', f'**{label} — {LABELS[lead["status"]]}**', '']
    if run['mode'] == 'demo':
        lines.extend(['> This demo replays bundled repository data. The business details and test objectives are illustrative hypotheses.', ''])
    elif run['mode'] == 'assess':
        lines.extend(['> This reassesses the saved case using the sources and stages recorded in the case file.', ''])
    if lead_option:
        lines.extend([_text(lead_option['business_change']), ''])
    elif lead['reason'] == 'tie':
        candidates = ', '.join(lead['candidate_ids'])
        lines.extend([f'Options {candidates} have the same recommendation level. Gather evidence that distinguishes them before choosing.', ''])
    elif lead['reason'] == 'all_stopped':
        lines.extend(['All options met an evidence-backed stopping condition. See the reasons for each option below.', ''])
    elif discovery and not options:
        lines.extend([_no_discovery_options(discovery, sources), ''])
    else:
        lines.extend(['This run did not identify an option linking a technical capability to a sourced business problem.', ''])
    if discovery and options:
        lines.extend([
            'Once trial data is available, use `compare` to choose based on the cost and defect rate of each approach on the same cases.',
            '',
        ])
    if discovery and (discovery['candidates'] or discovery['skipped_lenses']):
        lines.extend(_discovery_lines(discovery, sources))
    lines.extend([
        '## Question and scope', '', _bullet('Question', stages['plan']['research_question']),
        _bullet('Scope', stages['plan']['scope']),
        _bullet('Research stopping conditions', _items(stages['plan']['stop_conditions'])), '',
        '## Technical capabilities', '',
    ])
    for capability in capabilities.values():
        mode = 'Reuse the implementation' if capability['reuse_mode'] == 'reuse' else 'Transfer the principle'
        level = 'Cited code inspected' if capability['verification'] == 'code_inspected' else 'Based on published sources'
        lines.extend([
            f'### {capability["id"]} · {_text(capability["name"])}', '',
            _bullet('Mechanism', capability['mechanism'], _refs(capability['source_ids'], sources)),
            _bullet('Inputs and outputs', f'{_items(capability["inputs"])} → {_items(capability["outputs"])}'),
            _bullet('Preconditions', _items(capability['preconditions'])),
            _bullet('Failure modes to test', _items(capability['failure_modes'])),
            _bullet('Usage rights', capability['license_notes']),
            _bullet('Use and evidence level', f'{mode}. {level}.'), '',
        ])
    if not capabilities:
        lines.extend(['No technical capability has enough source evidence to propose.', ''])
    if stages['technology']['unknowns']:
        lines.extend([_bullet('Open questions', _items(stages['technology']['unknowns'])), ''])

    lines.extend(['## Current business process', ''])
    for problem in problems.values():
        level = 'Has a source marked by the user as customer evidence' if problem['customer_confirmed'] else 'Hypothesis to validate with customers'
        lines.extend([
            f'### {problem["id"]} · {_text(problem["segment"])}', '',
            _bullet('Problem', problem['pain'], _refs(problem['source_ids'], sources)),
            _bullet('Buyer and operator', f'{problem["buyer"]} / {problem["operator"]}'),
            _bullet('Current steps', ' → '.join(problem['current_workflow']) or 'No data available.'),
            _bullet('Data to request', _items(problem['data_available'])),
            _bullet('Baseline', problem['baseline']),
            _bullet('Available alternatives', _items(problem['alternatives'])),
            _bullet('Status and evidence gaps', f'{level}. {_items(problem["unknowns"])}'), '',
        ])
    if not problems:
        lines.extend(['No business problem has enough source evidence to propose.', ''])
    if stages['business']['unknowns']:
        lines.extend([_bullet('Open questions', _items(stages['business']['unknowns'])), ''])

    lines.extend(['## Options and tests', ''])
    for decision in run['decisions']:
        option = options[decision['option_id']]
        review = reviews[option['id']]
        proof = ', '.join(option['capability_ids'])
        title = f'{option["id"]} · {option["title"]} · {LABELS[decision["status"]]}'
        lines.extend([
            f'### {_text(title)}', '',
            _bullet('Process change', option['business_change'], _refs(option['source_ids'], sources)),
            _bullet('Technical and business evidence', f'{proof} → {option["problem_id"]}'),
            _bullet('Proposed workflow', ' → '.join(option['workflow'])),
            _bullet('Exception handling', _items(option['exceptions'])),
            _bullet('Integration point', option['integration']),
            _bullet('Compared with', option['baseline_option']),
            _bullet('KPIs and measurement', _items(option['kpis'])),
            _bullet('Cost assumptions', _items(option['cost_assumptions'])),
            _bullet('Pilot design', option['pilot']),
            _bullet('Stopping condition', option['stop_rule']),
            _bullet('Strongest counterargument', review['strongest_counterargument'], _refs(review['source_ids'], sources)),
            _bullet('Assessment reasons', _items(review['reasons'])),
            _bullet('Evidence that could change the decision', _items(review['unknowns'])),
            _bullet('Next verification step', review['next_test']),
        ])
        if origin := option.get('discovery_id'):
            lines.append(_bullet('Originating hypothesis', origin))
        elif discovery:
            lines.append(_bullet('Origin of the option', 'Review of the current process and available solutions.'))
        if trial := option.get('trial'):
            mark = 'at least' if trial['direction'] == 'at_least' else 'at most'
            lines.extend([
                _bullet('Matched case set', trial['population']),
                _bullet('Comparator', trial['comparator']),
                _bullet('Proposed acceptance threshold', f'{trial["measurement"]} — {mark} {trial["threshold"]} {trial["unit"]}.'),
            ])
        else:
            lines.append(_bullet('Test design', 'Agree on the case set, comparator, measurement, and threshold before proposing a pilot.'))
        lines.extend(['', '| Condition | Status | Evidence |', '|---|---|---|'])
        for gate, value in decision['gates'].items():
            basis = decision['gate_basis'][gate]
            lines.append(f'| {GATE_LABELS[gate]} | {GATE_VALUES[value]} | {_text(basis["note"])} |')
        lines.append('')
        for gate, basis in decision['gate_basis'].items():
            for anchor in basis['anchors']:
                effect = 'supporting' if anchor['effect'] == 'supports' else 'contradicting'
                lines.append(_bullet(
                    GATE_LABELS[gate], f'The source excerpt was assessed as {effect} — “{anchor["quote"]}”',
                    _refs([anchor['source_id']], sources),
                ))
            if attestation := basis.get('attestation'):
                lines.append(_bullet(
                    f'Attestation for {GATE_LABELS[gate].lower()}', f'“{attestation["quote"]}”',
                    _refs([attestation['source_id']], sources),
                ))
        lines.append('')
    challenge = run.get('challenge', {})
    if status := challenge.get('status'):
        statuses = {
            'disabled': 'This run did not perform an additional search for contrary evidence.',
            'no_queries': 'No suitable option or public query was available to search for contrary evidence.',
            'no_new_sources': 'The search for contrary evidence did not yield new sources.',
            'review_failed': 'New sources were found, but the follow-up review did not finish.',
            'revised': 'The options were reassessed with additional sources. The original assessment remains in run.json.',
        }
        lines.extend(['## Search for contrary evidence', '', statuses[status], ''])
        if challenge['queries']:
            lines.extend([_bullet('Queries used', _items(challenge['queries'])), ''])
        if challenge['source_ids']:
            lines.extend([_bullet('New sources', 'Material added to this run.', _refs(challenge['source_ids'], sources)), ''])
    if run['warnings']:
        lines.extend(['## Limitations of this run', ''])
        lines.extend(f'- {_text(note)}' for note in run['warnings'])
        lines.append('')

    lines.extend(['## Saved sources', ''])
    for source in sources.values():
        date_note = f' · {_text(source["date"])}' if source['date'] else ''
        title = f'{source["id"]} · {_text(source["title"])}'
        label = f'[{title}]({_url(source["url"])})' if source['url'] else title
        lines.append(f'- {label}{date_note} — {_text(source["provenance"])}')
    if not sources:
        lines.append('This run did not yield usable sources.')
    lines.extend(['', 'See `evidence.json` for source excerpts and `run.json` for the results of each step.', ''])
    return '\n'.join(lines)


def write_outputs(out, run, evidence):
    out = Path(out)
    if out.exists() or out.is_symlink():
        raise FileExistsError(f'Output directory already exists: {out}')
    out.parent.mkdir(parents=True, exist_ok=True)
    documents = {
        'solution-brief.md': render_brief(run, evidence),
        'evidence.json': json.dumps(evidence, ensure_ascii=False, indent=2) + '\n',
        'run.json': json.dumps(run, ensure_ascii=False, indent=2) + '\n',
    }
    with TemporaryDirectory(prefix='.tech-to-b2b-', dir=out.parent) as temporary:
        directory = Path(temporary) / 'result'
        directory.mkdir()
        for filename, content in documents.items():
            (directory / filename).write_text(content, encoding='utf-8', newline='\n')
        if out.exists() or out.is_symlink():
            raise FileExistsError(f'Output directory already exists: {out}')
        directory.rename(out)
