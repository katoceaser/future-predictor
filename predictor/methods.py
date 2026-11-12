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


def ask_model(model, page, year, earlier, now, excerpt):
    """One call per page: the model sees the page as it stood in `year` and its state two years earlier."""
    path = CACHE / model.replace(':', '_').replace('/', '_') / f"{page['id']}-{year}.json"
    if path.exists():
        return json.loads(path.read_text())
    facts = [{'id': fid, 'statement': LABEL[fid],
              f'true_in_{year - 2}': None if earlier is None else bool(earlier[fid]),
              f'true_in_{year}': bool(now[fid])} for fid in now]
    system = (f'You forecast how web pages change. It is November {year}. For the page described, estimate for each '
              f'statement the probability (0 to 1) that it will be true of the same page in November {year + 2}. '
              'Most facts persist, so move away from the current state only when you have a reason. '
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
