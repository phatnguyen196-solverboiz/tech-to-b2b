"""Build a bounded search for counterevidence and track the second review."""

from .decision import GATES


_QUERY_LIMIT = 380
_CHALLENGE_TERMS = (
    'existing software limitations alternatives',
    'implementation case failure data cost',
)


def challenge_queries(business_queries: list[str]) -> list[str]:
    """Derive up to two follow-up searches from the public business plan."""
    seeds = []
    seen = set()
    for query in business_queries:
        seed = ' '.join(query.split())
        normalized = seed.casefold()
        if seed and normalized not in seen:
            seeds.append(seed)
            seen.add(normalized)
        if len(seeds) == len(_CHALLENGE_TERMS):
            break
    if not seeds:
        return []

    queries = []
    for index, terms in enumerate(_CHALLENGE_TERMS):
        seed = seeds[index % len(seeds)]
        prefix = seed[:_QUERY_LIMIT - len(terms) - 1].rstrip()
        queries.append(f'{prefix} {terms}')
    return queries


def review_delta(initial: dict, revised: dict) -> list[dict]:
    """Compare validated reviews in original option order and fixed gate order."""
    before = {row['option_id']: row['gates'] for row in initial['reviews']}
    after = {row['option_id']: row['gates'] for row in revised['reviews']}
    option_ids = dict.fromkeys((*before, *after))

    changes = []
    for option_id in option_ids:
        previous = before.get(option_id, {})
        current = after.get(option_id, {})
        for gate in GATES:
            old, new = previous.get(gate), current.get(gate)
            if old != new:
                changes.append({'option_id': option_id, 'gate': gate, 'before': old, 'after': new})
    return changes
