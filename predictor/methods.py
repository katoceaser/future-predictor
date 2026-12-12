"""Contestants. Each returns {feature id: probability the statement is true two years after `now`}."""
import json
import os
import urllib.request
from pathlib import Path

from . import support
from .features import FEATURES, GROUP, LABEL

# The model is the owner's choice, set in the environment (see README, "Run it yourself"):
#   PREDICTOR_MODEL      model name, e.g. google/gemma-4-26b-it or gemma4:26b. Unset means trend only, no model.
#   PREDICTOR_MODEL_URL  base URL of any OpenAI-compatible API, e.g. https://openrouter.ai/api/v1
#                        or http://localhost:11434 for Ollama (native API, used when PREDICTOR_PROVIDER=ollama)
#   PREDICTOR_API_KEY    the provider's key; not needed for a local Ollama
#   PREDICTOR_PROVIDER   openai (default) or ollama
MODEL = os.getenv('PREDICTOR_MODEL', '')
MODEL_URL = os.getenv('PREDICTOR_MODEL_URL', 'https://openrouter.ai/api/v1').rstrip('/')
API_KEY = os.getenv('PREDICTOR_API_KEY', '')
PROVIDER = os.getenv('PREDICTOR_PROVIDER', 'openai')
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


SHARE_BINS = (0.0, 0.1, 0.25, 0.5, 0.75, 1.01)


def share_bin(p):
    return next(i for i in range(len(SHARE_BINS) - 1) if p < SHARE_BINS[i + 1])


def fit_context(transitions, strength=4.0):
    """Like fit_trend, but rates also depend on a context known at the forecast date, such as how widely
    other pages had adopted the fact or whether it worked in all browsers yet.
    `transitions` holds (before, after, context) with context[fid] a hashable label.
    Sparse cells borrow from the same context across the fact's group, then across all facts."""
    counts = {}
    for before, after, context in transitions:
        for fid in before:
            for scope in (fid, GROUP[fid], 'all'):
                seen = counts.setdefault((scope, before[fid], context[fid]), [0, 0])
                seen[0] += after[fid]
                seen[1] += 1

    def rate(fid, state, label):
        on, total = counts.get(('all', state, label), (0, 0))
        prior = (on + (1.0 if state else 0.0)) / (total + 1.0)
        for scope in (GROUP[fid], fid):
            on, total = counts.get((scope, state, label), (0, 0))
            prior = (on + strength * prior) / (total + strength)
        return prior
    return rate


def contextual(rate, now, context):
    return {fid: rate(fid, value, context[fid]) for fid, value in now.items()}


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
        browsers = support.statuses(year)
        for row in facts:
            row[f'share_of_other_sites_true_in_{year}'] = round(share[row['id']], 2)
            if before:
                row[f'share_of_other_sites_true_in_{year - 2}'] = round(before[row['id']], 2)
            if browsers[row['id']] != 'n/a':
                row[f'browser_support_in_{year}'] = browsers[row['id']]
    system = (f'You forecast how web pages change. It is November {year}. For the page described, estimate for each '
              f'statement the probability (0 to 1) that it will be true of the same page in November {year + 2}. '
              'Most facts persist, so move away from the current state only when you have a reason. '
              + ('Where given, the share of other sites with the same fact, now and two years ago, shows what is spreading '
                 'or fading across the web, and browser support shows whether a technique works for every visitor yet. '
                 if evidence else '') +
              'Return JSON mapping every statement id to a probability.')
    user = json.dumps({'page': page['url'], f'title_in_{year}': excerpt['title'],
                       f'opening_text_in_{year}': excerpt['text'], 'statements': facts})
    messages = [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]
    answer = _chat_ollama(model, messages, now) if PROVIDER == 'ollama' else _chat_openai(model, messages)
    forecast = {fid: min(1.0, max(0.0, float(answer[fid]))) for fid in now}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(forecast))
    return forecast


def _post(url, body, headers):
    request = urllib.request.Request(url, json.dumps(body).encode(), {'Content-Type': 'application/json', **headers})
    with urllib.request.urlopen(request, timeout=1800) as response:
        return json.loads(response.read())


def _chat_ollama(model, messages, now):
    schema = {'type': 'object', 'required': list(now),
              'properties': {fid: {'type': 'number', 'minimum': 0, 'maximum': 1} for fid in now}}
    # Keep reasoning short: one call per page has to stay in seconds, not minutes.
    think = 'low' if model.startswith('gpt-oss') else False
    reply = _post(MODEL_URL + '/api/chat', {'model': model, 'stream': False, 'format': schema, 'keep_alive': '10m',
                                            'think': think, 'options': {'temperature': 0, 'num_ctx': 8192},
                                            'messages': messages}, {})
    return json.loads(reply['message']['content'])


def _chat_openai(model, messages):
    """Any OpenAI-compatible chat API: OpenRouter, Together, Groq, Ollama's /v1, and others."""
    headers = {'Authorization': f'Bearer {API_KEY}'} if API_KEY else {}
    reply = _post(MODEL_URL + '/chat/completions', {'model': model, 'temperature': 0, 'messages': messages,
                                                    'response_format': {'type': 'json_object'}}, headers)
    text = reply['choices'][0]['message']['content']
    return json.loads(text[text.find('{'):text.rfind('}') + 1])  # tolerate code fences or a preamble
