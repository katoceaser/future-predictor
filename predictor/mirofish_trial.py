"""Drive one bounded MiroFish run over its HTTP API and log every step with timings.

python -m predictor.mirofish_trial <seed file> <out dir>
"""
import json
import sys
import time
import urllib.request
import uuid
from pathlib import Path

API = 'http://127.0.0.1:5001/api'
ROUNDS = 8
SIM_BUDGET_S = 45 * 60
START_HOUR = 9  # MiroFish always starts its clock at midnight, when almost no agent is active
UPLOADS = Path(__file__).resolve().parent.parent / 'engines' / 'mirofish' / 'backend' / 'uploads'
REQUIREMENT = (
    'It is November 2024. Simulate how developers, maintainers, companies adopting browser automation, and '
    'competing tools react over the next two years to the Playwright project shown in the evidence. '
    'The goal is to predict what the github.com/microsoft/playwright repository page will say and offer in '
    'November 2026: its README positioning, features it highlights (for example AI or agent use), and its audience.')

seed, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
log_path = out / 'log.jsonl'
started = time.time()


def log(step, **data):
    row = {'t': round(time.time() - started, 1), 'step': step, **data}
    with log_path.open('a', encoding='utf-8') as f:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')
    print(json.dumps(row, ensure_ascii=False)[:600], flush=True)


def call(method, path, body=None, timeout=900):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data, {'Content-Type': 'application/json', 'Accept-Language': 'en'}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {'success': False, 'http': e.code, 'error': e.read().decode('utf-8', 'replace')[:2000]}


def upload():
    boundary = uuid.uuid4().hex
    parts = []
    for name, value in (('simulation_requirement', REQUIREMENT), ('project_name', 'future-mode trial: playwright 2024 to 2026')):
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="files"; filename="{seed.name}"\r\n'
                 'Content-Type: text/markdown\r\n\r\n'.encode() + seed.read_bytes() + b'\r\n')
    parts.append(f'--{boundary}--\r\n'.encode())
    req = urllib.request.Request(API + '/graph/ontology/generate', b''.join(parts),
                                 {'Content-Type': f'multipart/form-data; boundary={boundary}', 'Accept-Language': 'en'}, method='POST')
    with urllib.request.urlopen(req, timeout=1800) as r:
        return json.loads(r.read())


def poll(label, fetch, done, limit_s):
    t0 = time.time()
    last = None
    while True:
        res = fetch()
        state = json.dumps(res.get('data', res), ensure_ascii=False)[:300]
        if state != last:
            log(label, status=state)
            last = state
        if done(res):
            return res
        if time.time() - t0 > limit_s:
            log(label + ' timeout', seconds=limit_s)
            return None
        time.sleep(15)


def status_of(res):
    d = res.get('data') or {}
    return str(d.get('status') or d.get('runner_status') or '').lower()


res = upload()
log('ontology', response=res)
project_id = res['data']['project_id']

res = call('POST', '/graph/build', {'project_id': project_id})
log('build started', response=res)
task_id = res['data']['task_id']
res = poll('build', lambda: call('GET', f'/graph/task/{task_id}'),
           lambda r: status_of(r) in ('completed', 'failed'), 45 * 60)
if not res or status_of(res) != 'completed':
    sys.exit('graph build did not complete')

res = call('POST', '/simulation/create', {'project_id': project_id, 'enable_twitter': True, 'enable_reddit': True})
log('create', response=res)
sim = res['data']['simulation_id']

res = call('POST', '/simulation/prepare', {'simulation_id': sim, 'parallel_profile_count': 3})
log('prepare started', response=res)
prep_task = (res.get('data') or {}).get('task_id')
res = poll('prepare', lambda: call('POST', '/simulation/prepare/status', {'task_id': prep_task, 'simulation_id': sim}),
           lambda r: status_of(r) in ('completed', 'ready', 'failed') or (r.get('data') or {}).get('already_prepared'), 45 * 60)
if not res or status_of(res) == 'failed':
    sys.exit('prepare did not complete')

# Shift every hour list so the first round is 09:00 simulated time instead of 00:00.
config_path = UPLOADS / 'simulations' / sim / 'simulation_config.json'
config = json.loads(config_path.read_text(encoding='utf-8'))
shift = lambda hours: sorted({(h - START_HOUR) % 24 for h in hours})
for key, value in config['time_config'].items():
    if key.endswith('_hours') and isinstance(value, list):
        config['time_config'][key] = shift(value)
for agent in config['agent_configs']:
    agent['active_hours'] = shift(agent.get('active_hours', []))
config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding='utf-8')
log('clock shifted', start_hour=START_HOUR, agents=len(config['agent_configs']))

# 'parallel' is the only runner script that logs actions and signals completion.
res = call('POST', '/simulation/start', {'simulation_id': sim, 'platform': 'parallel', 'max_rounds': ROUNDS,
                                          'enable_graph_memory_update': False, 'force': False})
log('start', response=res)
res = poll('run', lambda: call('GET', f'/simulation/{sim}/run-status'),
           lambda r: status_of(r) in ('completed', 'stopped', 'failed', 'error') or ((r.get('data') or {}).get('reddit_completed') and (r.get('data') or {}).get('twitter_completed')), SIM_BUDGET_S)
if res is None or status_of(res) == 'running':
    log('stop', response=call('POST', '/simulation/stop', {'simulation_id': sim}))

actions = call('GET', f'/simulation/{sim}/actions?limit=500')
(out / 'actions.json').write_text(json.dumps(actions, ensure_ascii=False, indent=1), encoding='utf-8')
log('actions saved', count=len((actions.get('data') or {}).get('actions', []) if isinstance(actions.get('data'), dict) else actions.get('data') or []))

res = call('POST', '/report/generate', {'simulation_id': sim})
log('report started', response=res)
rtask = (res.get('data') or {}).get('task_id')
poll('report', lambda: call('POST', '/report/generate/status', {'task_id': rtask, 'simulation_id': sim}),
     lambda r: status_of(r) in ('completed', 'failed'), 45 * 60)
report = call('GET', f'/report/by-simulation/{sim}')
sections = call('GET', f"/report/{(report.get('data') or {}).get('report_id')}/sections")
(out / 'sections.json').write_text(json.dumps(sections, ensure_ascii=False, indent=1), encoding='utf-8')
(out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
log('done', project_id=project_id, simulation_id=sim)
