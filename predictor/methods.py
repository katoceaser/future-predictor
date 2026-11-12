"""Contestants. Each returns {feature id: probability the statement is true two years after `now`}."""
import json
import os
import urllib.request
from pathlib import Path

from .features import FEATURES, GROUP, LABEL

OLLAMA = os.getenv('FUTURE_PREDICTOR_OLLAMA', 'http://100.83.181.11:11434')
CACHE = Path(__file__).resolve().parent.parent / 'results' / 'model-cache'


def persistence(now):
    """Nothing changes. Any method worth using has to beat this."""
    return {fid: float(value) for fid, value in now.items()}


def fit_trend(transitions, strength=4.0):
    """Learn from past (before, after) pairs how often each fact turns on or stays on over two years.
    Sparse per-fact counts are pulled toward the rate for the fact's group (content or design)."""
    counts = {}
    for before, after in transitions:
        for fid in before:
            for key in ((fid, before[fid]), (GROUP[fid], before[fid])):
                seen = counts.setdefault(key, [0, 0])
                seen[0] += after[fid]
                seen[1] += 1
    rates = {}
    for fid, group, _, _ in FEATURES:
        for state in (0, 1):
            on, total = counts.get((group, state), (0, 0))
            prior = (on + (1.0 if state else 0.0)) / (total + 1.0)
            on, total = counts.get((fid, state), (0, 0))
            rates[fid, state] = (on + strength * prior) / (total + strength)
    return rates


def trend(rates, now):
    return {fid: rates[fid, value] for fid, value in now.items()}


def adoption(facts_by_page, year, exclude):
    """Share of the other pages for which each fact was true in `year`, and its share two years before.
    Built only from snapshots dated `year` or earlier, so it carries no knowledge of the outcome."""
    def share(y):
        rows = [years[y] for pid, years in facts_by_page.items() if pid != exclude and y in years]
        return {fid: sum(r[fid] for r in rows) / len(rows) for fid in LABEL} if rows else None
    return share(year), share(year - 2)


def fit_peer(transitions_with_share, bins=(0.0, 0.1, 0.25, 0.5, 0.75, 1.01), strength=4.0):
    """Like fit_trend, but rates also depend on how widely the fact was already adopted by other pages.
    Features spread: a fact most peers have is more likely to be switched on."""
    def bin_of(p):
        return next(i for i in range(len(bins) - 1) if p < bins[i + 1])
    counts = {}
    for before, after, share in transitions_with_share:
        for fid in before:
            for key in ((fid, before[fid], bin_of(share[fid])), (GROUP[fid], before[fid], bin_of(share[fid])), ('all', before[fid], bin_of(share[fid]))):
                seen = counts.setdefault(key, [0, 0])
                seen[0] += after[fid]
                seen[1] += 1

    def rate(fid, state, share):
        b = bin_of(share)
        on, total = counts.get(('all', state, b), (0, 0))
        prior = (on + (1.0 if state else 0.0)) / (total + 1.0)
        on, total = counts.get((GROUP[fid], state, b), (0, 0))
        prior = (on + strength * prior) / (total + strength)
        on, total = counts.get((fid, state, b), (0, 0))
        return (on + strength * prior) / (total + strength)
    return rate


def peer(rate, now, share):
    return {fid: rate(fid, value, share[fid]) for fid, value in now.items()}


def ask_model(model, page, year, earlier, now, excerpt, evidence=None):
    """One call per page: the model sees the page as it stood in `year` and its state two years earlier.
    With `evidence`, it also sees how widely each fact was adopted across other pages then and two years before."""
    variant = model.replace(':', '_').replace('/', '_') + ('-evidence' if evidence else '')
    path = CACHE / variant / f"{page['id']}-{year}.json"
    if path.exists():
        return json.loads(path.read_text())
    facts = [{'id': fid, 'statement': LABEL[fid],
              f'true_in_{year - 2}': None if earlier is None else bool(earlier[fid]),
              f'true_in_{year}': bool(now[fid])} for fid in now]
    if evidence:
        share, before = evidence
        for row in facts:
            row[f'share_of_other_sites_true_in_{year}'] = round(share[row['id']], 2)
            if before:
                row[f'share_of_other_sites_true_in_{year - 2}'] = round(before[row['id']], 2)
    system = (f'You forecast how web pages change. It is November {year}. For the page described, estimate for each '
              f'statement the probability (0 to 1) that it will be true of the same page in November {year + 2}. '
              'Most facts persist, so move away from the current state only when you have a reason. '
              + ('Where given, the share of other sites with the same fact, now and two years ago, shows what is spreading '
                 'or fading across the web. ' if evidence else '') +
              'Return JSON mapping every statement id to a probability.')
    user = json.dumps({'page': page['url'], f'title_in_{year}': excerpt['title'],
                       f'opening_text_in_{year}': excerpt['text'], 'statements': facts})
    schema = {'type': 'object', 'required': list(now),
              'properties': {fid: {'type': 'number', 'minimum': 0, 'maximum': 1} for fid in now}}
    # Keep reasoning short: one call per page has to stay in seconds, not minutes.
    think = 'low' if model.startswith('gpt-oss') else False
    body = json.dumps({'model': model, 'stream': False, 'format': schema, 'keep_alive': '10m', 'think': think,
                       'options': {'temperature': 0, 'num_ctx': 8192},
                       'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]})
    request = urllib.request.Request(OLLAMA + '/api/chat', body.encode(), {'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=1800) as response:
        reply = json.loads(response.read())
    answer = json.loads(reply['message']['content'])
    forecast = {fid: min(1.0, max(0.0, float(answer[fid]))) for fid in now}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(forecast))
    return forecast
