"""Backtest: predict 2026 from what was known in 2024, then mark against the real 2026 pages."""
import hashlib
import json
from datetime import date
from pathlib import Path

from . import collect, methods, support
from .features import FEATURES, GROUP, LABEL, english, excerpt, extract

RESULTS = Path(__file__).resolve().parent.parent / 'results'
FORECASTS = Path(__file__).resolve().parent.parent / 'forecasts'


def observed():
    """{page id: {year: facts}} for every snapshot on disk, plus the 2024 and 2026 excerpts."""
    facts, excerpts = {}, {}
    for page in collect.pages():
        for year in collect.YEARS:
            snapshot = collect.load(page['id'], year)
            if snapshot and english(snapshot):
                facts.setdefault(page['id'], {})[year] = extract(snapshot)
                excerpts[page['id'], year] = excerpt(snapshot)
    return facts, excerpts


def pairs(facts, start):
    return [(years[start], years[start + 2]) for years in facts.values() if start in years and start + 2 in years]


def peer_context(facts, year, exclude):
    share = methods.adoption(facts, year, exclude)[0]
    return {fid: methods.share_bin(share[fid]) for fid in share}


def support_context(year):
    return support.statuses(year)


def context_pairs(facts, start, context):
    """(before, after, context at `start`) for each page seen at both ends."""
    return [(years[start], years[start + 2], context(facts, start, pid))
            for pid, years in facts.items() if start in years and start + 2 in years]


def mark(forecasts, truth, before):
    """Brier score (0 is perfect, 0.25 is a coin flip) overall and by group, and how changes were handled."""
    rows = {}
    for scope in ('all', 'content', 'design'):
        items = [(forecasts[p][f], truth[p][f], before[p][f]) for p in forecasts for f in forecasts[p]
                 if scope == 'all' or GROUP[f] == scope]
        changed = [(prob, actual) for prob, actual, was in items if actual != was]
        stayed = [(prob, actual) for prob, actual, was in items if actual == was]
        rows[scope] = {
            'n': len(items),
            'brier': sum((prob - actual) ** 2 for prob, actual, _ in items) / len(items),
            'changes': len(changed),
            'changes_caught': sum((prob > 0.5) == bool(actual) for prob, actual in changed),
            'false_alarms': sum((prob > 0.5) != bool(actual) for prob, actual in stayed),
        }
    return rows


def backtest(models):
    facts, excerpts = observed()
    rates = methods.fit_trend(pairs(facts, 2020) + pairs(facts, 2022))
    test = [page for page in collect.pages() if {2024, 2026} <= set(facts.get(page['id'], {}))]
    truth = {page['id']: facts[page['id']][2026] for page in test}
    before = {page['id']: facts[page['id']][2024] for page in test}

    contexts = {
        'Trend + peer adoption': peer_context,
        'Trend + browser support': lambda f, year, pid: support_context(year),
        'Trend + peer adoption + browser support': lambda f, year, pid: {
            fid: (bin_, status) for (fid, bin_), status in zip(peer_context(f, year, pid).items(), support_context(year).values())},
    }
    shares = {p: methods.adoption(facts, 2024, exclude=p) for p in before}

    entries = {
        'No change (baseline)': {p: methods.persistence(now) for p, now in before.items()},
        'Trend from 2020-2024': {p: methods.trend(rates, now) for p, now in before.items()},
    }
    for name, context in contexts.items():
        rate = methods.fit_context(context_pairs(facts, 2020, context) + context_pairs(facts, 2022, context))
        entries[name] = {p: methods.contextual(rate, now, context(facts, 2024, p)) for p, now in before.items()}
    for spec in models:
        model, _, extra = spec.partition('+')
        with_evidence = extra == 'evidence'
        answers = {}
        for page in test:
            pid = page['id']
            print(f'{spec}: {pid}', flush=True)
            try:
                answers[pid] = methods.ask_model(model, page, 2024, facts[pid].get(2022), before[pid], excerpts[pid, 2024],
                                                 evidence=shares[pid] if with_evidence else None)
            except Exception as error:  # one bad reply must not lose a long run
                print(f'   failed: {error}', flush=True)
        if len(answers) == len(test):
            name = model + (' with peer evidence' if with_evidence else '')
            base = 'Trend + peer adoption + browser support' if with_evidence else 'Trend from 2020-2024'
            entries[f'Model {name}'] = answers
            entries[f'{base} + {name}'] = {p: {f: (answers[p][f] + entries[base][p][f]) / 2
                                               for f in answers[p]} for p in answers}
        else:
            print(f'{model}: left off the scoreboard, {len(test) - len(answers)} pages failed')

    board = {name: mark(forecasts, truth, before) for name, forecasts in entries.items()}
    baseline = board['No change (baseline)']
    lines = ['# Scoreboard: predicting November 2026 from November 2024', '',
             f'{len(test)} pages, {len(FEATURES)} yes/no facts per page, read mechanically from archived HTML and CSS. '
             f'Trend rates learned from {len(pairs(facts, 2020))} page pairs for 2020 to 2022 and '
             f'{len(pairs(facts, 2022))} for 2022 to 2024.', '',
             'Error is the Brier score: 0 is perfect, 0.25 is a coin flip. "vs baseline" is how much of the '
             'no-change error the method removed; negative means worse than assuming nothing changes.', '']
    for scope in ('all', 'content', 'design'):
        base = baseline[scope]
        lines += [f'## {scope.capitalize()} facts ({base["n"]} predictions, {base["changes"]} actually changed)', '',
                  '| Method | Error | vs baseline | Changes caught | False alarms |', '| --- | --- | --- | --- | --- |']
        for name, rows in sorted(board.items(), key=lambda item: item[1][scope]['brier']):
            row = rows[scope]
            skill = 1 - row['brier'] / base['brier'] if base['brier'] else 0
            lines.append(f"| {name} | {row['brier']:.3f} | {skill:+.0%} | {row['changes_caught']} of {row['changes']} "
                         f"| {row['false_alarms']} of {row['n'] - row['changes']} |")
        lines.append('')
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / 'scoreboard.md').write_text('\n'.join(lines), encoding='utf-8')
    (RESULTS / 'backtest.json').write_text(json.dumps(
        {'board': board, 'truth': truth, 'before': before, 'forecasts': entries}, indent=1))
    print('\n'.join(lines))


FORECAST_MODEL = 'gemma4:26b'  # the best-scoring blend on the backtest of 12 Nov 2026


def forecast():
    """Predict November 2028 with every method, trained on every transition we have.
    The file is fingerprinted and appended to forecasts/LEDGER.md so it can be marked in 2028 without dispute."""
    facts, excerpts = observed()
    rates = methods.fit_trend(pairs(facts, 2020) + pairs(facts, 2022) + pairs(facts, 2024))
    by_id = {page['id']: page for page in collect.pages()}
    pages = {}
    for pid, years in facts.items():
        if 2026 not in years:
            continue
        now = years[2026]
        trend = methods.trend(rates, now)
        try:
            model = methods.ask_model(FORECAST_MODEL, by_id[pid], 2026, years.get(2024), now, excerpts[pid, 2026])
        except Exception as error:
            print(f'{pid}: model failed, trend only: {error}', flush=True)
            model = None
        pages[pid] = [{'id': f, 'statement': LABEL[f], 'true_in_2026': bool(now[f]),
                       'trend': round(trend[f], 3),
                       'model': None if model is None else round(model[f], 3),
                       'blend': round(trend[f] if model is None else (trend[f] + model[f]) / 2, 3)} for f in now]
        print(pid, flush=True)
    today = date.today().isoformat()
    body = json.dumps({'made': today, 'target': '2028-11', 'model': FORECAST_MODEL,
                       'methods': {'trend': 'trend from 2020-2026', 'model': FORECAST_MODEL, 'blend': 'mean of trend and model'},
                       'pages': pages}, indent=1)
    digest = hashlib.sha256(body.encode()).hexdigest()
    FORECASTS.mkdir(exist_ok=True)
    path = FORECASTS / f'{today}.json'
    path.write_text(body)
    ledger = FORECASTS / 'LEDGER.md'
    if not ledger.exists():
        ledger.write_text('# Forecast ledger\n\nOne line per forecast file. Commit each line the day it is made; '
                          'the fingerprint (SHA-256 of the file) proves the file was not changed afterwards.\n\n'
                          '| Made | File | Pages | Fingerprint |\n| --- | --- | --- | --- |\n')
    with ledger.open('a') as f:
        f.write(f'| {today} | {path.name} | {len(pages)} | `{digest}` |\n')
    print(path, 'sha256', digest)
