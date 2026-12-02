"""Render a Vietnamese, source-linked decision brief and write run artifacts."""

import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.parse import quote


LABELS = {'pilot': 'Đề xuất pilot', 'verify_more': 'Xác minh thêm', 'stop': 'Dừng phương án'}
GATE_LABELS = {
    'owner': 'Người phụ trách', 'data': 'Dữ liệu thử', 'baseline': 'Mốc so sánh',
    'rights': 'Quyền sử dụng', 'advantage': 'Lợi thế so với lựa chọn hiện tại',
}
GATE_VALUES = {'confirmed': 'Đã xác nhận', 'unknown': 'Cần xác minh', 'failed': 'Không đạt'}
LENS_LABELS = {
    'mechanism_transfer': 'Chuyển nguyên lý từ lĩnh vực khác',
    'inverse_signal': 'Suy ra trạng thái khó quan sát từ dấu hiệu gián tiếp',
    'waste_or_constraint': 'Tận dụng phần bỏ đi hoặc một ràng buộc',
}
DISCOVERY_LABELS = {
    'incumbent_match': 'Đã có tiền lệ cùng cơ chế',
    'undecided': 'Chưa đủ căn cứ phân biệt',
    'testable_difference': 'Có khác biệt để kiểm thử',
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
    return ' · '.join(values) if values else 'Chưa có dữ liệu.'


def _no_discovery_options(discovery, sources):
    if discovery['status'] == 'failed':
        return 'Vòng tìm hướng mới gặp lỗi và phiên chưa có phương án đủ dữ kiện. Xem giới hạn ở cuối bản thảo.'
    if discovery['status'] == 'insufficient_context':
        return 'Cần bổ sung hồ sơ công khai về năng lực kỹ thuật hoặc vấn đề doanh nghiệp để ghép thành giả thuyết.'
    if discovery['status'] == 'no_candidates':
        return 'Các hướng khảo sát chưa tạo được giả thuyết gắn một cơ chế với một quyết định của người mua.'
    judgments = discovery['assessments']
    if all(row['status'] == 'incumbent_match' for row in judgments):
        return 'Mỗi giả thuyết đều trùng cơ chế với một tiền lệ đã dẫn nguồn. Cần tìm một quyết định nghiệp vụ khác để khảo sát.'
    if any(row['status'] == 'testable_difference' for row in judgments):
        return 'Đã nhận diện khác biệt có thể kiểm thử. Phiên này chưa triển khai được khác biệt đó thành phương án nghiệp vụ.'
    searches = discovery['searches']
    if all(row['status'] == 'not_searched' for row in searches):
        return 'Chưa chạy tra cứu tiền lệ cho các giả thuyết. Cần đối chiếu tài liệu gốc trước khi chọn hướng phát triển.'
    if all(not row['source_ids'] for row in searches):
        return 'Lượt tra cứu chưa thu được nguồn về tiền lệ. Cần mở rộng truy vấn hoặc bổ sung tài liệu về giải pháp gần nhất.'
    has_original_quote = any(
        not sources[anchor['source_id']]['provenance'].casefold().startswith('tavily search excerpt')
        for row in judgments for anchor in row['anchors']
    )
    if not has_original_quote:
        return 'Đã có kết quả tra cứu, song chưa có đoạn dẫn từ tài liệu gốc để so sánh từng giả thuyết với tiền lệ.'
    return 'Chưa có giả thuyết nào cho thấy khác biệt kiểm thử được so với tiền lệ đã đối chiếu. Xem phần còn thiếu ở từng giả thuyết.'


def _discovery_lines(discovery, sources):
    lines = ['## Giả thuyết và tiền lệ gần nhất', '']
    assessments = {row['candidate_id']: row for row in discovery['assessments']}
    for candidate in discovery['candidates']:
        key = candidate['id']
        review = assessments[key]
        trial = candidate['pilot']
        direction = 'ít nhất' if trial['direction'] == 'at_least' else 'tối đa'
        lines.extend([
            f'### {key} · {_text(candidate["title"])} · {DISCOVERY_LABELS[review["status"]]}', '',
            _bullet('Hướng khảo sát', LENS_LABELS[candidate['lens']]),
            _bullet('Người mua và thời điểm quyết định', f'{candidate["buyer"]} — {candidate["customer_event"]}'),
            _bullet('Cơ chế đề xuất', candidate['mechanism']),
            _bullet('Khác biệt giả định', candidate['difference_hypothesis']),
            _bullet('Giải pháp hiện có', candidate['incumbent']),
            _bullet('Cách làm ít tốn kém', candidate['cheap_alternative']),
            _bullet('Tiền lệ gần nhất', review['closest_precedent']),
            _bullet('Kết quả đối chiếu', review['comparison']),
        ])
        for anchor in review['anchors']:
            source_id = anchor['source_id']
            snippet = sources[source_id]['provenance'].casefold().startswith('tavily search excerpt')
            label = 'Trích kết quả tìm kiếm' if snippet else 'Trích tài liệu gốc'
            lines.append(_bullet(label, f'“{anchor["quote"]}”', _refs([source_id], sources)))
        lines.extend([
            _bullet('Phép thử tiếp theo', review['next_test']),
            _bullet('Tập ca thử và đối chứng', f'{trial["population"]} — {trial["comparator"]}'),
            _bullet('Ngưỡng đề xuất', f'{trial["measurement"]} — {direction} {trial["threshold"]} {trial["unit"]}'),
            _bullet('Điều kiện bác bỏ', trial['kill_criterion']), '',
        ])
    for row in discovery['skipped_lenses']:
        reason = 'trùng cơ chế và tình huống với giả thuyết trước' if row['reason'] == 'duplicate' else 'chưa đề xuất được giả thuyết'
        lines.append(_bullet('Hướng đã bỏ qua', f'{LENS_LABELS[row["lens"]]} — {reason}.'))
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
    label = 'Mức sẵn sàng thử nghiệm' if discovery else 'Quyết định đề xuất'
    lines = [f'# {_text(heading)}', '', f'**{label} — {LABELS[lead["status"]]}**', '']
    if run['mode'] == 'demo':
        lines.extend(['> Bản mẫu chạy lại dữ liệu kèm repo. Thông tin doanh nghiệp và mục tiêu thử là giả thuyết minh họa.', ''])
    elif run['mode'] == 'assess':
        lines.extend(['> Đánh giá hồ sơ đã lưu từ nguồn và các bước được ghi trong tệp ca.', ''])
    if lead_option:
        lines.extend([_text(lead_option['business_change']), ''])
    elif lead['reason'] == 'tie':
        candidates = ', '.join(lead['candidate_ids'])
        lines.extend([f'Các phương án {candidates} có cùng mức quyết định. Cần dữ kiện phân biệt trước khi chọn.', ''])
    elif lead['reason'] == 'all_stopped':
        lines.extend(['Mọi phương án đã gặp điều kiện dừng có căn cứ. Xem lý do từng phương án bên dưới.', ''])
    elif discovery and not options:
        lines.extend([_no_discovery_options(discovery, sources), ''])
    else:
        lines.extend(['Phiên này chưa có phương án nối được năng lực kỹ thuật với vấn đề có nguồn.', ''])
    if discovery and options:
        lines.extend([
            'Khi có dữ liệu thử, dùng `compare` để chọn theo chi phí và tỷ lệ lỗi của từng cách trên cùng tập ca.',
            '',
        ])
    if discovery and (discovery['candidates'] or discovery['skipped_lenses']):
        lines.extend(_discovery_lines(discovery, sources))
    lines.extend([
        '## Câu hỏi và phạm vi', '', _bullet('Câu hỏi', stages['plan']['research_question']),
        _bullet('Phạm vi', stages['plan']['scope']),
        _bullet('Điều kiện dừng nghiên cứu', _items(stages['plan']['stop_conditions'])), '',
        '## Năng lực kỹ thuật', '',
    ])
    for capability in capabilities.values():
        mode = 'Tái sử dụng triển khai' if capability['reuse_mode'] == 'reuse' else 'Chuyển nguyên lý'
        level = 'Đã đọc mã dẫn nguồn' if capability['verification'] == 'code_inspected' else 'Theo nguồn công bố'
        lines.extend([
            f'### {capability["id"]} · {_text(capability["name"])}', '',
            _bullet('Cơ chế', capability['mechanism'], _refs(capability['source_ids'], sources)),
            _bullet('Đầu vào và đầu ra', f'{_items(capability["inputs"])} → {_items(capability["outputs"])}'),
            _bullet('Điều kiện áp dụng', _items(capability['preconditions'])),
            _bullet('Lỗi cần thử', _items(capability['failure_modes'])),
            _bullet('Quyền sử dụng', capability['license_notes']),
            _bullet('Cách dùng và mức bằng chứng', f'{mode}. {level}.'), '',
        ])
    if not capabilities:
        lines.extend(['Chưa có năng lực kỹ thuật đủ nguồn để đề xuất.', ''])
    if stages['technology']['unknowns']:
        lines.extend([_bullet('Còn thiếu', _items(stages['technology']['unknowns'])), ''])

    lines.extend(['## Quy trình doanh nghiệp hiện tại', ''])
    for problem in problems.values():
        level = 'Có nguồn do người dùng ghi là từ khách hàng' if problem['customer_confirmed'] else 'Giả thuyết cần kiểm tra với khách hàng'
        lines.extend([
            f'### {problem["id"]} · {_text(problem["segment"])}', '',
            _bullet('Vấn đề', problem['pain'], _refs(problem['source_ids'], sources)),
            _bullet('Người mua và người thao tác', f'{problem["buyer"]} / {problem["operator"]}'),
            _bullet('Các bước hiện tại', ' → '.join(problem['current_workflow']) or 'Chưa có dữ liệu.'),
            _bullet('Dữ liệu để hỏi', _items(problem['data_available'])),
            _bullet('Mốc so sánh', problem['baseline']),
            _bullet('Lựa chọn có sẵn', _items(problem['alternatives'])),
            _bullet('Trạng thái và dữ kiện còn thiếu', f'{level}. {_items(problem["unknowns"])}'), '',
        ])
    if not problems:
        lines.extend(['Chưa có vấn đề doanh nghiệp đủ nguồn để đề xuất.', ''])
    if stages['business']['unknowns']:
        lines.extend([_bullet('Còn thiếu', _items(stages['business']['unknowns'])), ''])

    lines.extend(['## Phương án và phép thử', ''])
    for decision in run['decisions']:
        option = options[decision['option_id']]
        review = reviews[option['id']]
        proof = ', '.join(option['capability_ids'])
        title = f'{option["id"]} · {option["title"]} · {LABELS[decision["status"]]}'
        lines.extend([
            f'### {_text(title)}', '',
            _bullet('Thay đổi nghiệp vụ', option['business_change'], _refs(option['source_ids'], sources)),
            _bullet('Căn cứ kỹ thuật và nghiệp vụ', f'{proof} → {option["problem_id"]}'),
            _bullet('Luồng đề xuất', ' → '.join(option['workflow'])),
            _bullet('Xử lý ngoại lệ', _items(option['exceptions'])),
            _bullet('Điểm tích hợp', option['integration']),
            _bullet('So với', option['baseline_option']),
            _bullet('KPI và cách đo', _items(option['kpis'])),
            _bullet('Giả định chi phí', _items(option['cost_assumptions'])),
            _bullet('Thiết kế pilot', option['pilot']),
            _bullet('Điều kiện dừng', option['stop_rule']),
            _bullet('Phản biện mạnh nhất', review['strongest_counterargument'], _refs(review['source_ids'], sources)),
            _bullet('Lý do đánh giá', _items(review['reasons'])),
            _bullet('Dữ kiện có thể đổi quyết định', _items(review['unknowns'])),
            _bullet('Bước xác minh tiếp theo', review['next_test']),
        ])
        if origin := option.get('discovery_id'):
            lines.append(_bullet('Giả thuyết đã dẫn tới phương án', origin))
        elif discovery:
            lines.append(_bullet('Nguồn phương án', 'Nhánh đánh giá quy trình và giải pháp có sẵn.'))
        if trial := option.get('trial'):
            mark = 'ít nhất' if trial['direction'] == 'at_least' else 'tối đa'
            lines.extend([
                _bullet('Tập ca đối chứng', trial['population']),
                _bullet('Phương án đối chứng', trial['comparator']),
                _bullet('Ngưỡng nghiệm thu đề xuất', f'{trial["measurement"]} — {mark} {trial["threshold"]} {trial["unit"]}.'),
            ])
        else:
            lines.append(_bullet('Thiết kế phép thử', 'Cần thống nhất tập ca, phương án đối chứng, phép đo và ngưỡng trước khi đề xuất pilot.'))
        lines.extend(['', '| Điều kiện | Trạng thái | Căn cứ |', '|---|---|---|'])
        for gate, value in decision['gates'].items():
            basis = decision['gate_basis'][gate]
            lines.append(f'| {GATE_LABELS[gate]} | {GATE_VALUES[value]} | {_text(basis["note"])} |')
        lines.append('')
        for gate, basis in decision['gate_basis'].items():
            for anchor in basis['anchors']:
                effect = 'ủng hộ' if anchor['effect'] == 'supports' else 'phản bác'
                lines.append(_bullet(
                    GATE_LABELS[gate], f'Đoạn nguồn được đánh giá là {effect} — “{anchor["quote"]}”',
                    _refs([anchor['source_id']], sources),
                ))
            if attestation := basis.get('attestation'):
                lines.append(_bullet(
                    f'Xác nhận cho {GATE_LABELS[gate].lower()}', f'“{attestation["quote"]}”',
                    _refs([attestation['source_id']], sources),
                ))
        lines.append('')
    challenge = run.get('challenge', {})
    if status := challenge.get('status'):
        statuses = {
            'disabled': 'Phiên không chạy lượt tìm phản bác bổ sung.',
            'no_queries': 'Chưa có phương án hoặc truy vấn công khai phù hợp để tìm phản bác.',
            'no_new_sources': 'Đã tìm phản bác và chưa thu được nguồn mới.',
            'review_failed': 'Có nguồn mới nhưng đánh giá bổ sung chưa hoàn thành.',
            'revised': 'Đã đánh giá lại phương án với nguồn bổ sung. Đánh giá ban đầu còn trong run.json.',
        }
        lines.extend(['## Lượt tìm phản bác', '', statuses[status], ''])
        if challenge['queries']:
            lines.extend([_bullet('Truy vấn đã dùng', _items(challenge['queries'])), ''])
        if challenge['source_ids']:
            lines.extend([_bullet('Nguồn mới', 'Tài liệu đã thêm vào phiên.', _refs(challenge['source_ids'], sources)), ''])
    if run['warnings']:
        lines.extend(['## Giới hạn của phiên nghiên cứu', ''])
        lines.extend(f'- {_text(note)}' for note in run['warnings'])
        lines.append('')

    lines.extend(['## Nguồn đã lưu', ''])
    for source in sources.values():
        date_note = f' · {_text(source["date"])}' if source['date'] else ''
        title = f'{source["id"]} · {_text(source["title"])}'
        label = f'[{title}]({_url(source["url"])})' if source['url'] else title
        lines.append(f'- {label}{date_note} — {_text(source["provenance"])}')
    if not sources:
        lines.append('Phiên này chưa thu được nguồn dùng được.')
    lines.extend(['', 'Xem `evidence.json` để đọc đoạn nguồn và `run.json` để kiểm tra kết quả từng bước.', ''])
    return '\n'.join(lines)


def write_outputs(out, run, evidence):
    out = Path(out)
    if out.exists() or out.is_symlink():
        raise FileExistsError(f'Thư mục đầu ra đã tồn tại: {out}')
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
            raise FileExistsError(f'Thư mục đầu ra đã tồn tại: {out}')
        directory.rename(out)
