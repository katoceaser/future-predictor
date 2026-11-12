"""Freeze page snapshots from the Internet Archive: HTML plus up to 25 stylesheets per capture."""
import gzip
import json
import re
import time
import urllib.error
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOTS = ROOT / 'data' / 'snapshots'
YEARS = (2020, 2022, 2024, 2026)
MONTH_DAY = '1112'
MAX_DRIFT_DAYS = 150
MAX_BYTES = 4_000_000
MAX_SHEETS = 25
PAUSE = 2.0
AGENT = 'future-predictor/0.1 (retrospective page study)'


def pages():
    return json.loads((ROOT / 'pages.json').read_text())


def snapshot_path(page_id, year):
    return SNAPSHOTS / page_id / f'{year}.json.gz'


def load(page_id, year):
    path = snapshot_path(page_id, year)
    if not path.exists():
        return None
    data = json.loads(gzip.decompress(path.read_bytes()))
    return None if data.get('missing') else data


def fetch(timestamp, url):
    """Return (capture timestamp, text) for the capture nearest to timestamp. `id_` asks for the original bytes."""
    address = f'https://web.archive.org/web/{timestamp}id_/{url}'
    for attempt in range(4):
        time.sleep(PAUSE * (attempt + 1))
        try:
            request = urllib.request.Request(address, headers={'User-Agent': AGENT})
            with urllib.request.urlopen(request, timeout=60) as response:
                found = re.search(r'/web/(\d{14})', response.geturl())
                body = response.read(MAX_BYTES)
                if body[:2] == b'\x1f\x8b':  # the archive stored the original gzip bytes
                    body = zlib.decompressobj(31).decompress(body)
                charset = response.headers.get_content_charset() or 'utf-8'
                return (found.group(1) if found else None), body.decode(charset, 'replace')
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None, None
            last = error
        except OSError as error:
            last = error
    raise RuntimeError(f'{address}: {last}')


def collect_one(page, year):
    target = f'{year}{MONTH_DAY}000000'
    stamp, html = fetch(target, page['url'])
    if not stamp:
        return {'missing': 'no capture'}
    drift = abs((datetime.strptime(stamp[:8], '%Y%m%d') - datetime.strptime(target[:8], '%Y%m%d')).days)
    if drift > MAX_DRIFT_DAYS:
        return {'missing': f'nearest capture {stamp[:8]} is {drift} days from target'}
    links = re.findall(r'<link\b[^>]*>', html, re.I)
    sheets = []
    for link in links:
        if not re.search(r'rel=["\']?[^"\'>]*stylesheet', link, re.I):
            continue
        href = re.search(r'href=["\']?([^"\'\s>]+)', link, re.I)
        if href:
            sheets.append(urljoin(page['url'], href.group(1).replace('&amp;', '&')))
    def sheet_text(sheet):
        try:
            return fetch(stamp, sheet)[1]
        except RuntimeError as error:
            print('   stylesheet skipped:', error, flush=True)

    with ThreadPoolExecutor(2) as pool:
        css = [text for text in pool.map(sheet_text, sheets[:MAX_SHEETS]) if text]
    return {'url': page['url'], 'target': target, 'captured': stamp, 'html': html, 'css': css,
            'stylesheets_linked': len(sheets)}


def collect():
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(collect_page, pages()))


def collect_page(page):
    for year in YEARS:
        path = snapshot_path(page['id'], year)
        if path.exists():
            continue
        try:
            data = collect_one(page, year)
        except RuntimeError as error:
            print(f"{page['id']} {year}: failed, will retry on next run: {error}", flush=True)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(gzip.compress(json.dumps(data).encode()))
        print(f"{page['id']} {year}: {data.get('missing') or data['captured']}", flush=True)
