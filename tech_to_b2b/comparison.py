"""Compare operating alternatives on the same measured or simulated cases."""

from decimal import Context, Decimal, localcontext
from fractions import Fraction
import math

from .contracts import ValidationError


KIND_LABELS = {'current': 'Current', 'buy': 'Buy', 'build': 'Build'}


def _object(value, path):
    if not isinstance(value, dict):
        raise ValidationError(f'{path} must be a JSON object.')
    return value


def _text(value, path):
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f'{path} must be a nonempty string.')
    return value


def _positive_integer(value, path):
    if type(value) is not int or value <= 0:
        raise ValidationError(f'{path} must be a positive integer.')
    return value


def _amount(value, path):
    if type(value) not in (int, float) or value < 0 or (type(value) is float and not math.isfinite(value)):
        raise ValidationError(f'{path} must be finite and nonnegative.')
    return Fraction(str(value)) if type(value) is float else Fraction(value)


def _percentage(value, path):
    amount = _amount(value, path)
    if amount > 100:
        raise ValidationError(f'{path} must be between 0 and 100.')
    return amount


def _options(raw_options, baseline):
    if not isinstance(raw_options, list) or len(raw_options) < 2:
        raise ValidationError('options must contain at least two options.')
    options = {}
    for index, raw in enumerate(raw_options):
        path = f'options[{index}]'
        option = _object(raw, path)
        option_id = _text(option.get('id'), f'{path}.id')
        if option_id in options:
            raise ValidationError(f'Duplicate option ID: {option_id!r}.')
        kind = _text(option.get('kind'), f'{path}.kind')
        if kind not in KIND_LABELS:
            raise ValidationError(f'{path}.kind must be current, buy, or build.')
        options[option_id] = {
            'id': option_id,
            'label': _text(option.get('label'), f'{path}.label'),
            'kind': kind,
            'fixed_cost': _amount(option.get('fixed_cost'), f'{path}.fixed_cost'),
        }
    if baseline not in options or options[baseline]['kind'] != 'current':
        raise ValidationError('baseline must point to a current option in options.')
    return options


def _totals(raw_cases, options):
    if not isinstance(raw_cases, list):
        raise ValidationError('cases must be a list of comparison cases.')
    costs = dict.fromkeys(options, Fraction(0))
    defects = dict.fromkeys(options, 0)
    case_ids = set()
    for index, raw in enumerate(raw_cases):
        path = f'cases[{index}]'
        case = _object(raw, path)
        case_id = _text(case.get('id'), f'{path}.id')
        if case_id in case_ids:
            raise ValidationError(f'Duplicate case ID: {case_id!r}.')
        case_ids.add(case_id)
        results = _object(case.get('results'), f'{path}.results')
        if results.keys() != options.keys():
            raise ValidationError(f'{path}.results must contain exactly one result per option.')
        for option_id, raw_result in results.items():
            result_path = f'{path}.results[{option_id!r}]'
            result = _object(raw_result, result_path)
            cost = _amount(result.get('cost'), f'{result_path}.cost')
            if type(result.get('passed')) is not bool:
                raise ValidationError(f'{result_path}.passed must be true or false.')
            costs[option_id] += cost
            defects[option_id] += int(not result['passed'])
    return costs, defects


def _recommend(options, baseline, count, min_cases, min_savings):
    if count < min_cases:
        return 'insufficient_evidence', None, 'below_min_cases'
    eligible = [option for option in options.values() if option['quality_eligible']]
    if not eligible:
        return 'no_eligible_option', None, 'all_above_defect_limit'
    lowest = min(option['unit_cost'] for option in eligible)
    best = [option for option in eligible if option['unit_cost'] == lowest]
    incumbent = options[baseline]
    winner = best[0]
    if incumbent['quality_eligible']:
        if incumbent['unit_cost'] == lowest:
            return 'retain_baseline', baseline, 'incumbent_lowest_cost'
        if winner['savings_pct'] < min_savings:
            return 'retain_baseline', baseline, 'below_min_savings'
    if len(best) > 1:
        return 'tie', None, 'tied_lowest_cost'
    reason = 'clears_savings_threshold' if incumbent['quality_eligible'] else 'incumbent_above_defect_limit'
    return 'recommend', winner['id'], reason


def _decimal(value):
    if not isinstance(value, Fraction):
        return value
    with localcontext(Context(prec=28)):
        return Decimal(value.numerator) / Decimal(value.denominator)


def compare(payload: object) -> dict:
    """Validate paired observations and choose the lowest-cost eligible option."""
    data = _object(payload, 'Comparison file')
    label = _text(data.get('label'), 'label')
    basis = _text(data.get('basis'), 'basis')
    if basis not in ('simulated', 'observed'):
        raise ValidationError('basis must be simulated or observed.')
    currency = _text(data.get('currency'), 'currency')
    unit = _text(data.get('unit'), 'unit')
    baseline = _text(data.get('baseline'), 'baseline')
    volume = _positive_integer(data.get('volume'), 'volume')
    min_cases = _positive_integer(data.get('min_cases'), 'min_cases')
    min_savings = _percentage(data.get('min_savings_pct'), 'min_savings_pct')
    max_defects = _percentage(data.get('max_defect_pct'), 'max_defect_pct')
    options = _options(data.get('options'), baseline)
    costs, defects = _totals(data.get('cases'), options)
    count = len(data['cases'])

    for option_id, option in options.items():
        fixed_per_unit = option['fixed_cost'] / volume
        avg_cost = costs[option_id] / count if count else None
        defect_pct = Fraction(100 * defects[option_id], count) if count else None
        option.update(
            avg_variable_cost=avg_cost,
            fixed_cost_per_unit=fixed_per_unit,
            unit_cost=avg_cost + fixed_per_unit if count else None,
            defects=defects[option_id],
            defect_pct=defect_pct,
            quality_eligible=defect_pct <= max_defects if count else None,
        )

    baseline_cost = options[baseline]['unit_cost']
    for option in options.values():
        delta = baseline_cost - option['unit_cost'] if count else None
        option['savings_per_unit'] = delta
        option['savings_pct'] = 100 * delta / baseline_cost if baseline_cost else None

    status, recommended, reason = _recommend(options, baseline, count, min_cases, min_savings)
    return {
        'label': label, 'basis': basis, 'currency': currency, 'unit': unit,
        'baseline': baseline, 'case_count': count, 'volume': volume, 'min_cases': min_cases,
        'min_savings_pct': _decimal(min_savings), 'max_defect_pct': _decimal(max_defects),
        'status': status, 'recommended': recommended, 'reason': reason,
        'options': [{key: _decimal(value) for key, value in option.items()} for option in options.values()],
    }


def _display(value, suffix=''):
    if value is None:
        return '—'
    return f'{value:,.2f}{suffix}'


def _inline(value):
    return ' '.join(value.split()).replace('|', r'\|')


def render_comparison(result: dict) -> str:
    """Render a comparison in English with an explicit label for simulated results."""
    basis = 'SIMULATED' if result['basis'] == 'simulated' else 'OBSERVED'
    unit = _inline(result['unit'])
    currency = _inline(result['currency'])
    lines = [
        f'# {_inline(result["label"])}',
        '',
        f'{basis.title()} data. {result["case_count"]} paired cases; minimum required: {result["min_cases"]}.',
        f'Fixed-cost allocation volume: {result["volume"]:,} (unit: {unit}). '
        f'Maximum defect rate: {_display(result["max_defect_pct"], "%")}. '
        f'Minimum savings to replace a qualifying incumbent: {_display(result["min_savings_pct"], "%")}.',
        '',
        f'Costs and differences are in {currency}/{unit}. A positive difference is a saving against the baseline.',
        '',
        '| Approach | Type | Avg. variable cost | Allocated fixed cost | Total cost | Defect rate | Savings |',
        '|---|---|---:|---:|---:|---:|---:|',
    ]
    labels = {}
    for option in result['options']:
        label = _inline(option['label'])
        labels[option['id']] = label
        if option['id'] == result['baseline']:
            label += ' (baseline)'
        defects = _display(option['defect_pct'], '%')
        if option['quality_eligible'] is False:
            defects += ' (above limit)'
        savings = _display(option['savings_per_unit'])
        if option['savings_pct'] is not None:
            savings += f' ({_display(option["savings_pct"], "%")})'
        lines.append('| ' + ' | '.join([
            label, KIND_LABELS[option['kind']], _display(option['avg_variable_cost']),
            _display(option['fixed_cost_per_unit']), _display(option['unit_cost']),
            defects, savings,
        ]) + ' |')

    reasons = {
        'below_min_cases': 'Too few paired cases.',
        'all_above_defect_limit': 'All options exceed the defect limit.',
        'tied_lowest_cost': 'Several qualifying options tie for lowest cost.',
        'incumbent_lowest_cost': 'The baseline meets the defect limit and has the lowest cost.',
        'incumbent_above_defect_limit': 'The baseline exceeds the defect limit. The recommended option has the lowest cost among qualifying options.',
        'below_min_savings': 'Savings against the baseline do not meet the switching threshold.',
        'clears_savings_threshold': 'The option has the lowest cost among those that meet the defect limit and clears the savings threshold.',
    }
    recommendations = {'retain_baseline': 'Keep', 'recommend': 'Choose'}
    decision = 'No option selected.'
    if result['recommended'] is not None:
        decision = f'{recommendations[result["status"]]} {labels[result["recommended"]]}.'
    lines.extend(['', f'**{basis.title()} conclusion** · {decision} {reasons[result["reason"]]}'])
    return '\n'.join(lines)
