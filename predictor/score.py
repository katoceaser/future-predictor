"""Backtest: predict 2026 from what was known in 2024, then mark against the real 2026 pages."""
import hashlib
import json
from datetime import date
from pathlib import Path

from . import collect, methods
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

    entries = {
        'No change (baseline)': {p: methods.persistence(now) for p, now in before.items()},
        'Trend from 2020-2024': {p: methods.trend(rates, now) for p, now in before.items()},
    }
    for model in models:
        answers = {}
        for page in test:
            pid = page['id']
            print(f'{model}: {pid}', flush=True)
            try:
                answers[pid] = methods.ask_model(model, page, 2024, facts[pid].get(2022), before[pid], excerpts[pid, 2024])
            except Exception as error:  # one bad reply must not lose a long run
                print(f'   failed: {error}', flush=True)
        if len(answers) == len(test):
            entries[f'Model {model}'] = answers
            entries[f'Trend + {model}'] = {p: {f: (answers[p][f] + entries['Trend from 2020-2024'][p][f]) / 2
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


def forecast():
    """Predict November 2028 with the trend method, trained on every transition we have. Logged so it can be marked later."""
    facts, _ = observed()
    rates = methods.fit_trend(pairs(facts, 2020) + pairs(facts, 2022) + pairs(facts, 2024))
    pages = {}
    for pid, years in facts.items():
        if 2026 not in years:
            continue
        now = years[2026]
        probs = methods.trend(rates, now)
        pages[pid] = [{'id': f, 'statement': LABEL[f], 'true_in_2026': bool(now[f]), 'probability_true_in_2028': round(probs[f], 3)}
                      for f in now]
    body = json.dumps({'made': date.today().isoformat(), 'target': '2028-11', 'method': 'trend', 'pages': pages}, indent=1)
    FORECASTS.mkdir(exist_ok=True)
    path = FORECASTS / f'{date.today().isoformat()}-trend.json'
    path.write_text(body)
    print(path, 'sha256', hashlib.sha256(body.encode()).hexdigest())
