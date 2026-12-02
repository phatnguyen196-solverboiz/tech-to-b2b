"""Command line interface for the technology-to-business research workflow."""

import argparse
import json
import os
from pathlib import Path
import sys

from . import __version__
from .comparison import compare, render_comparison
from .contracts import ValidationError, validate_case, validate_url
from .model import ModelError, ResearchModel
from .report import LABELS, write_outputs
from .sources import SourceCollector
from .workflow import run_demo, run_research, run_saved_case


DEMO_CASE = Path(__file__).resolve().parents[1] / 'examples' / 'order-intake.json'
MAX_CASE_BYTES = 2_000_000


def _unique_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValidationError(f'Duplicate key in comparison file: {key!r}.')
        fields[key] = value
    return fields


def _load_json(path, *, unique_fields=False):
    with path.open('rb') as stream:
        raw = stream.read(MAX_CASE_BYTES + 1)
    if len(raw) > MAX_CASE_BYTES:
        raise ValidationError('The JSON file exceeds 2 MB.')
    try:
        return json.loads(raw.decode('utf-8-sig'), object_pairs_hook=_unique_fields if unique_fields else None)
    except ValidationError:
        raise
    except ValueError as error:
        raise ValidationError(f'The file must contain valid UTF-8 JSON. {error}') from None


def _load_case(path):
    return validate_case(_load_json(path))


def _parser():
    parser = argparse.ArgumentParser(
        prog='tech_to_b2b', description='Research technology and draft business solutions.',
    )
    parser.add_argument('--version', action='version', version=__version__)
    commands = parser.add_subparsers(dest='command', required=True)
    validate = commands.add_parser('validate', help='Validate case data and source references.')
    validate.add_argument('--case', type=Path, required=True)

    demo = commands.add_parser('demo', help='Replay the example case offline.')
    demo.add_argument('--case', type=Path, default=DEMO_CASE)
    demo.add_argument('--out', type=Path, required=True, help='New directory for the three output files.')

    assess = commands.add_parser('assess', help='Reassess a saved case using the decision rules.')
    assess.add_argument('--case', type=Path, required=True)
    assess.add_argument('--out', type=Path, required=True, help='New directory for the three output files.')

    comparison = commands.add_parser('compare', help='Compare cost and quality across the same cases.')
    comparison.add_argument('--file', type=Path, required=True, help='JSON containing a result for each approach on each case.')
    comparison.add_argument('--json', action='store_true', help='Output the results as JSON.')

    research = commands.add_parser('research', help='Research a new topic using the configured sources and model.')
    research.add_argument('--case', type=Path)
    research.add_argument('--topic', help='Technical topic, question, or technology to investigate.')
    research.add_argument('--industry', help='Industry or business segment to investigate.')
    research.add_argument('--market', help='Market or region of interest.')
    research.add_argument('--tech-url', action='append', default=[], help='Technical source URL; may be repeated.')
    research.add_argument('--business-url', action='append', default=[], help='Process or market source URL; may be repeated.')
    research.add_argument('--max-sources', choices=range(1, 13), default=6, type=int, help='Maximum number of sources per stage.')
    research.add_argument('--challenge-sources', type=int, choices=range(4), default=2,
                          help='Additional sources to challenge proposals when Tavily is available. Set to 0 to disable.')
    research.add_argument('--prior-art-sources', type=int, choices=range(3), default=2,
                          help='Prior-art sources per hypothesis when Tavily is available. Set to 0 to skip the search.')
    research.add_argument('--no-discovery', action='store_true', help='Use the pre-v0.3 research workflow.')
    research.add_argument('--out', type=Path, required=True, help='New directory for the three output files.')
    return parser


def _execute_research(args):
    case = _load_case(args.case) if args.case else {}
    overrides = {key: getattr(args, key) for key in ('topic', 'industry', 'market') if getattr(args, key) is not None}
    case = {**case, **overrides}
    # Recorded stage outputs are used only by demo mode.
    case.pop('stages', None)
    validate_case(case)
    for flag, urls in (('--tech-url', args.tech_url), ('--business-url', args.business_url)):
        for position, url in enumerate(urls, 1):
            validate_url(url, f'{flag} #{position}')
    tavily_key = os.getenv('TAVILY_API_KEY', '').strip()
    if not tavily_key and not (
        (args.tech_url or case.get('technical_sources'))
        and (args.business_url or case.get('business_sources'))
    ):
        raise ValidationError('Set TAVILY_API_KEY or provide sources for both the technical and business stages.')
    model_key = os.getenv('OPENAI_API_KEY', '').strip()
    if not model_key:
        raise ValidationError('The research command requires OPENAI_API_KEY. Use demo to replay the example offline.')
    model_id = os.getenv('OPENAI_MODEL', '').strip() or 'gpt-4.1-mini'
    model = ResearchModel(
        api_key=model_key, model=model_id,
        base_url=os.getenv('OPENAI_BASE_URL', '').strip() or 'https://api.openai.com/v1',
    )
    collector = SourceCollector(tavily_key=tavily_key, github_token=os.getenv('GITHUB_TOKEN', '').strip())
    run, evidence = run_research(
        case, model, collector, tech_urls=args.tech_url, business_urls=args.business_url,
        max_sources=args.max_sources, challenge_budget=args.challenge_sources if tavily_key else 0,
        discovery_enabled=not args.no_discovery, prior_art_budget=args.prior_art_sources if tavily_key else 0,
    )
    run['model'] = model_id
    return run, evidence


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        if args.command == 'validate':
            _load_case(args.case)
            print('Research case is valid.')
            return 0
        if args.command == 'compare':
            result = compare(_load_json(args.file, unique_fields=True))
            print(json.dumps(result, ensure_ascii=False, indent=2, default=str) if args.json else render_comparison(result))
            return 0
        if args.out.exists() or args.out.is_symlink():
            raise FileExistsError(f'Output directory already exists: {args.out}')
        if args.command == 'demo':
            run, evidence = run_demo(_load_case(args.case))
        elif args.command == 'assess':
            run, evidence = run_saved_case(_load_case(args.case))
        else:
            run, evidence = _execute_research(args)
        write_outputs(args.out, run, evidence)
        print(f'{LABELS[run["recommendation"]["status"]]} · {args.out / "solution-brief.md"}')
        return 0
    except (ValidationError, ModelError, OSError) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    raise SystemExit(main())
