"""Backtest: predict 2026 from what was known in 2024, then mark against the real 2026 pages."""
import hashlib
import json
from datetime import date
from pathlib import Path

from . import collect, methods, support
from .features import FEATURES, GROUP, LABEL, english, excerpt, extract

RESULTS = Path(__file__).resolve().parent.parent / 'results'
FORECASTS = Path(__file__).resolve().parent.parent / 'forecasts'


OBSERVED = RESULTS / 'observed.json'


def observed():
    """{page id: {year: facts}} for every snapshot on disk, plus the excerpts.
    The result is saved to results/observed.json, so a fresh copy of the repo (or a GitHub Actions run)
    can backtest and forecast without downloading 100 MB of archived pages again."""
    if not collect.SNAPSHOTS.exists():
        saved = json.loads(OBSERVED.read_text(encoding='utf-8'))
        facts = {pid: {int(y): f for y, f in years.items()} for pid, years in saved['facts'].items()}
        excerpts = {(pid, int(y)): e for pid, years in saved['excerpts'].items() for y, e in years.items()}
        return facts, excerpts
    facts, excerpts = {}, {}
    for page in collect.pages():
        for year in collect.YEARS:
            snapshot = collect.load(page['id'], year)
            if snapshot and english(snapshot):
                facts.setdefault(page['id'], {})[year] = extract(snapshot)
                excerpts[page['id'], year] = excerpt(snapshot)
    nested = {}
    for (pid, year), text in excerpts.items():
        nested.setdefault(pid, {})[year] = text
    RESULTS.mkdir(exist_ok=True)
    OBSERVED.write_text(json.dumps({'facts': facts, 'excerpts': nested}), encoding='utf-8')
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


TREND = 'Trend from 2020-2024'


def model_earns_its_place(model):
    """Use the model only if blending it with the trend beat the trend alone on the backtest.
    A model that has never been backtested is backtested first (alongside those already on the board)."""
    path = RESULTS / 'backtest.json'
    board = json.loads(path.read_text())['board'] if path.exists() else {}
    if f'{TREND} + {model}' not in board:
        print(f'{model} is not on the scoreboard yet: backtesting it first', flush=True)
        known = [name[len('Model '):].replace(' with peer evidence', '+evidence')
                 for name in board if name.startswith('Model ')]
        backtest(known + [model])
        board = json.loads(path.read_text())['board']
    blend = board.get(f'{TREND} + {model}')
    if blend is None:
        print(f'{model}: backtest incomplete, forecasting with the trend only', flush=True)
        return False
    if blend['all']['brier'] >= board[TREND]['all']['brier']:
        print(f'{model}: did not beat the trend on the backtest, forecasting with the trend only', flush=True)
        return False
    return True


def write_rates(rates, made):
    """The trend method as plain numbers: for each fact, the chance it is true two years on, given whether it
    is true now. Future Mode applies these to any page it reads live, so sites outside pages.json get a forecast too."""
    board = json.loads((RESULTS / 'backtest.json').read_text())['board']
    skill = 1 - board[TREND]['all']['brier'] / board['No change (baseline)']['all']['brier']
    body = {'made': made, 'method': 'trend from 2020-2026', 'backtest_skill': round(skill, 3),
            'facts': [{'id': fid, 'group': group, 'statement': label,
                       'if_false': round(rates[fid, 0], 4), 'if_true': round(rates[fid, 1], 4)}
                      for fid, group, label, _ in FEATURES]}
    (FORECASTS / 'rates.json').write_text(json.dumps(body, indent=1))


def forecast():
    """Predict November 2028 with every method, trained on every transition we have.
    The file is fingerprinted and appended to forecasts/LEDGER.md so it can be marked in 2028 without dispute.
    forecasts/latest.json always holds the newest one, at a fixed address the extension can read."""
    model_name = methods.MODEL if methods.MODEL and model_earns_its_place(methods.MODEL) else None
    facts, excerpts = observed()
    rates = methods.fit_trend(pairs(facts, 2020) + pairs(facts, 2022) + pairs(facts, 2024))
    by_id = {page['id']: page for page in collect.pages()}
    pages = {}
    failures_in_a_row = 0
    for pid, years in facts.items():
        if 2026 not in years:
            continue
        now = years[2026]
        trend = methods.trend(rates, now)
        model = None
        if model_name and failures_in_a_row < 3:  # a down server should not cost 20 seconds per page
            try:
                model = methods.ask_model(model_name, by_id[pid], 2026, years.get(2024), now, excerpts[pid, 2026])
                failures_in_a_row = 0
            except Exception as error:
                failures_in_a_row += 1
                print(f'{pid}: model failed, trend only: {error}', flush=True)
                if failures_in_a_row == 3:
                    print('3 model failures in a row: the rest of the pages use the trend only', flush=True)
        pages[pid] = [{'id': f, 'statement': LABEL[f], 'true_in_2026': bool(now[f]),
                       'trend': round(trend[f], 3),
                       'model': None if model is None else round(model[f], 3),
                       'blend': round(trend[f] if model is None else (trend[f] + model[f]) / 2, 3)} for f in now]
        print(pid, flush=True)
    today = date.today().isoformat()
    body = json.dumps({'made': today, 'target': '2028-11', 'model': model_name,
                       'methods': {'trend': 'trend from 2020-2026', 'model': model_name,
                                   'blend': 'mean of trend and model, or the trend alone where there is no model answer'},
                       'pages': pages}, indent=1)
    digest = hashlib.sha256(body.encode()).hexdigest()
    FORECASTS.mkdir(exist_ok=True)
    path = FORECASTS / f'{today}.json'
    path.write_text(body)
    (FORECASTS / 'latest.json').write_text(body)
    write_rates(rates, today)
    ledger = FORECASTS / 'LEDGER.md'
    if not ledger.exists():
        ledger.write_text('# Forecast ledger\n\nOne line per forecast file. Commit each line the day it is made; '
                          'the fingerprint (SHA-256 of the file) proves the file was not changed afterwards.\n\n'
                          '| Made | File | Pages | Fingerprint |\n| --- | --- | --- | --- |\n')
    with ledger.open('a') as f:
        f.write(f'| {today} | {path.name} | {len(pages)} | `{digest}` |\n')
    print(path, 'sha256', digest)
