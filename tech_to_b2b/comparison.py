"""Compare operating alternatives on the same measured or simulated cases."""

from decimal import Context, Decimal, localcontext
from fractions import Fraction
import math

from .contracts import ValidationError


KIND_LABELS = {'current': 'Đang dùng', 'buy': 'Mua', 'build': 'Tự xây'}


def _object(value, path):
    if not isinstance(value, dict):
        raise ValidationError(f'{path} phải là đối tượng JSON.')
    return value


def _text(value, path):
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f'{path} phải là chuỗi có nội dung.')
    return value


def _positive_integer(value, path):
    if type(value) is not int or value <= 0:
        raise ValidationError(f'{path} phải là số nguyên dương.')
    return value


def _amount(value, path):
    if type(value) not in (int, float) or value < 0 or (type(value) is float and not math.isfinite(value)):
        raise ValidationError(f'{path} phải là số hữu hạn từ 0 trở lên.')
    return Fraction(str(value)) if type(value) is float else Fraction(value)


def _percentage(value, path):
    amount = _amount(value, path)
    if amount > 100:
        raise ValidationError(f'{path} phải nằm trong khoảng 0–100.')
    return amount


def _options(raw_options, baseline):
    if not isinstance(raw_options, list) or len(raw_options) < 2:
        raise ValidationError('options phải có ít nhất hai phương án.')
    options = {}
    for index, raw in enumerate(raw_options):
        path = f'options[{index}]'
        option = _object(raw, path)
        option_id = _text(option.get('id'), f'{path}.id')
        if option_id in options:
            raise ValidationError(f'Mã phương án trùng lặp: {option_id!r}.')
        kind = _text(option.get('kind'), f'{path}.kind')
        if kind not in KIND_LABELS:
            raise ValidationError(f'{path}.kind phải là current, buy hoặc build.')
        options[option_id] = {
            'id': option_id,
            'label': _text(option.get('label'), f'{path}.label'),
            'kind': kind,
            'fixed_cost': _amount(option.get('fixed_cost'), f'{path}.fixed_cost'),
        }
    if baseline not in options or options[baseline]['kind'] != 'current':
        raise ValidationError('baseline phải trỏ đến một phương án current trong options.')
    return options


def _totals(raw_cases, options):
    if not isinstance(raw_cases, list):
        raise ValidationError('cases phải là danh sách ca so sánh.')
    costs = dict.fromkeys(options, Fraction(0))
    defects = dict.fromkeys(options, 0)
    case_ids = set()
    for index, raw in enumerate(raw_cases):
        path = f'cases[{index}]'
        case = _object(raw, path)
        case_id = _text(case.get('id'), f'{path}.id')
        if case_id in case_ids:
            raise ValidationError(f'Mã ca trùng lặp: {case_id!r}.')
        case_ids.add(case_id)
        results = _object(case.get('results'), f'{path}.results')
        if results.keys() != options.keys():
            raise ValidationError(f'{path}.results phải có đúng một kết quả cho mỗi phương án.')
        for option_id, raw_result in results.items():
            result_path = f'{path}.results[{option_id!r}]'
            result = _object(raw_result, result_path)
            cost = _amount(result.get('cost'), f'{result_path}.cost')
            if type(result.get('passed')) is not bool:
                raise ValidationError(f'{result_path}.passed phải là true hoặc false.')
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
    data = _object(payload, 'Tệp so sánh')
    label = _text(data.get('label'), 'label')
    basis = _text(data.get('basis'), 'basis')
    if basis not in ('simulated', 'observed'):
        raise ValidationError('basis phải là simulated hoặc observed.')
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
    """Render a Vietnamese comparison with an explicit label for simulated results."""
    basis = 'MÔ PHỎNG' if result['basis'] == 'simulated' else 'QUAN SÁT'
    unit = _inline(result['unit'])
    currency = _inline(result['currency'])
    lines = [
        f'# {_inline(result["label"])}',
        '',
        f'Dữ liệu {basis.lower()}. Số ca ghép cặp {result["case_count"]}/{result["min_cases"]} ca tối thiểu.',
        f'Phân bổ chi phí cố định theo {result["volume"]:,} {unit}. '
        f'Ngưỡng lỗi tối đa {_display(result["max_defect_pct"], "%")} và '
        f'mức tiết kiệm tối thiểu {_display(result["min_savings_pct"], "%")} khi thay phương án đang dùng đạt chuẩn.',
        '',
        f'Chi phí và chênh lệch tính bằng {currency}/{unit}. Chênh lệch dương nghĩa là tiết kiệm so với đối chứng.',
        '',
        '| Phương án | Loại | Biến phí TB | Cố định phân bổ | Tổng chi phí | Tỷ lệ lỗi | Tiết kiệm |',
        '|---|---|---:|---:|---:|---:|---:|',
    ]
    labels = {}
    for option in result['options']:
        label = _inline(option['label'])
        labels[option['id']] = label
        if option['id'] == result['baseline']:
            label += ' (đối chứng)'
        defects = _display(option['defect_pct'], '%')
        if option['quality_eligible'] is False:
            defects += ' (vượt ngưỡng)'
        savings = _display(option['savings_per_unit'])
        if option['savings_pct'] is not None:
            savings += f' ({_display(option["savings_pct"], "%")})'
        lines.append('| ' + ' | '.join([
            label, KIND_LABELS[option['kind']], _display(option['avg_variable_cost']),
            _display(option['fixed_cost_per_unit']), _display(option['unit_cost']),
            defects, savings,
        ]) + ' |')

    reasons = {
        'below_min_cases': 'Chưa đủ số ca ghép cặp.',
        'all_above_defect_limit': 'Tất cả phương án vượt ngưỡng lỗi.',
        'tied_lowest_cost': 'Có nhiều phương án đạt ngưỡng lỗi cùng mức chi phí thấp nhất.',
        'incumbent_lowest_cost': 'Đối chứng đạt ngưỡng lỗi và có chi phí thấp nhất.',
        'incumbent_above_defect_limit': 'Đối chứng vượt ngưỡng lỗi. Phương án đề xuất có chi phí thấp nhất trong số phương án đạt ngưỡng.',
        'below_min_savings': 'Mức tiết kiệm so với đối chứng chưa đạt ngưỡng đổi phương án.',
        'clears_savings_threshold': 'Phương án có chi phí thấp nhất trong số phương án đạt ngưỡng lỗi và đạt mức tiết kiệm yêu cầu.',
    }
    recommendations = {'retain_baseline': 'Giữ', 'recommend': 'Chọn'}
    decision = 'Chưa chọn phương án.'
    if result['recommended'] is not None:
        decision = f'{recommendations[result["status"]]} {labels[result["recommended"]]}.'
    lines.extend(['', f'**Kết luận {basis.lower()}** · {decision} {reasons[result["reason"]]}'])
    return '\n'.join(lines)
