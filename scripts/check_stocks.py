"""Daily closing prices for every stock in news/stocks.json (free Yahoo Finance chart API), uploaded to the
Supabase table stock_snap for the app's stock pages, watchlist and paper trading.

Runs inside the hourly news workflow but refreshes at most every 3 hours (news_meta k='stocks_at'), so Yahoo is
asked ~8 times a day. A symbol that fails is skipped (its previous data stays); the step never fails the workflow.
Also saves each symbol's market / sector / ETF flag and the USD, SGD and HKD ringgit rates (news_meta k='stk_info').
Run locally with --check to just print every symbol with Yahoo's own name (to spot a wrong code)."""
import json, os, sys, time, datetime, re, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = json.load(open(os.path.join(ROOT, 'news', 'stocks.json'), encoding='utf-8'))['stocks']
UA = {'User-Agent': 'Mozilla/5.0 (compatible; investing-guide/1.0)'}
conf = open(os.path.join(ROOT, 'docs', 'config.js'), encoding='utf-8').read()
URL = re.search(r"SUPABASE_URL:\s*'([^']+)'", conf).group(1)
KEY = re.search(r"SUPABASE_ANON_KEY:\s*'([^']+)'", conf).group(1)
KEEP = 60   # daily closes kept per stock

def sb(method, path, body=None, prefer=None):
    h = {'apikey': KEY, 'Content-Type': 'application/json', 'x-ingest-key': os.environ.get('INGEST_KEY', '')}
    if prefer: h['Prefer'] = prefer
    req = urllib.request.Request(URL + '/rest/v1/' + path, data=json.dumps(body).encode() if body is not None else None, method=method, headers=h)
    with urllib.request.urlopen(req, timeout=30) as r:
        t = r.read().decode(); return json.loads(t) if t.strip().startswith(('[', '{')) else t

def fetch(s):
    url = 'https://query1.finance.yahoo.com/v8/finance/chart/' + urllib.parse.quote(s['y']) + '?range=6mo&interval=1d'
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
        res = json.load(r)['chart']['result'][0]
    m = res['meta']; cl = res['indicators']['quote'][0]['close']
    pts = [(time.strftime('%Y-%m-%d', time.gmtime(t + (m.get('gmtoffset') or 0))), round(c, 4)) for t, c in zip(res.get('timestamp') or [], cl) if c is not None][-KEEP:]
    return m, pts

def main():
    check = '--check' in sys.argv
    if not check:
        if not os.environ.get('INGEST_KEY'): print('INGEST_KEY missing: stock prices skipped'); return
        try:
            r = sb('GET', 'news_meta?k=eq.stocks_at&select=v'); last = (r[0]['v'] or {}).get('at') if r else None
            if last and (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(last)).total_seconds() < 3 * 3600:
                print('stock prices refreshed less than 3 hours ago; skipped'); return
        except Exception as e:
            print('could not read stocks_at, refreshing anyway:', e)
    rows, bad = [], []
    for s in S:
        try:
            m, pts = fetch(s)
            if len(pts) < 2: raise ValueError('no data')
            if check: print(f"OK  {s['y']:10s} ours={s['name']:35s} yahoo={(m.get('longName') or m.get('shortName') or '?')[:40]:40s} last={pts[-1][1]}")
            rows.append({'y': s['y'], 'code': s['code'], 'name': s['name'], 'cur': m.get('currency', ''), 'x': [p[0] for p in pts], 'v': [p[1] for p in pts],
                         'updated_at': datetime.datetime.now(datetime.timezone.utc).isoformat()})
        except Exception as e:
            bad.append(s['y']); print(f"skip {s['y']}: {type(e).__name__} {getattr(e, 'code', '')}")
        time.sleep(0.4)
    print(f'{len(rows)} stocks ok, {len(bad)} skipped {bad}')
    fx = {}
    for cur in ('USD', 'SGD', 'HKD'):   # ringgit value of one unit, for paper trading in RM
        try:
            m, pts = fetch({'y': cur + 'MYR=X'})
            if pts and 0.01 < pts[-1][1] < 100: fx[cur] = pts[-1][1]
        except Exception as e:
            print(f'fx {cur}: {type(e).__name__}')
    print('fx', fx)
    if check or not rows: return
    info = {s['y']: [s.get('mkt', ''), s.get('sector', ''), s.get('kind', 'stock')] for s in S}
    try:
        sb('POST', 'stock_snap?on_conflict=y', rows, 'resolution=merge-duplicates,return=minimal')
        sb('POST', 'news_meta?on_conflict=k', [{'k': 'stk_info', 'v': {'info': info, 'fx': fx}}], 'resolution=merge-duplicates,return=minimal')
        sb('POST', 'news_meta?on_conflict=k', [{'k': 'stocks_at', 'v': {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'ok': len(rows), 'bad': bad}}], 'resolution=merge-duplicates,return=minimal')
        print('uploaded', len(rows))
    except Exception as e:
        print('::warning::stock price upload failed:', str(e)[:200])

def fetch_hist(y):
    """5 years of weekly closes plus dividends (per share, in the stock's currency)."""
    url = 'https://query1.finance.yahoo.com/v8/finance/chart/' + urllib.parse.quote(y) + '?range=5y&interval=1wk&events=div'
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
        res = json.load(r)['chart']['result'][0]
    off = res['meta'].get('gmtoffset') or 0
    pts = [(time.strftime('%Y-%m-%d', time.gmtime(t + off)), round(c, 4)) for t, c in zip(res.get('timestamp') or [], res['indicators']['quote'][0]['close']) if c is not None]
    div = sorted((time.strftime('%Y-%m-%d', time.gmtime(int(d['date']) + off)), round(d['amount'], 4)) for d in ((res.get('events') or {}).get('dividends') or {}).values())
    return {'x': [p[0] for p in pts], 'v': [p[1] for p in pts], 'd': [list(d) for d in div]}

def main_hist():
    """Once per Malaysian day: long history for the stock page ranges, dividend yield and the DCA backtest
    (news_meta k='h:<symbol>', plus h:USDMYR=X / SGDMYR=X / HKDMYR=X for ringgit conversion)."""
    if not os.environ.get('INGEST_KEY'): return
    day = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)).date().isoformat()
    try:
        r = sb('GET', 'news_meta?k=eq.hist_at&select=v')
        if r and (r[0]['v'] or {}).get('day') == day: print('long history already updated today'); return
    except Exception as e:
        print('could not read hist_at:', e)
    rows, bad = [], []
    for y in [s['y'] for s in S] + ['USDMYR=X', 'SGDMYR=X', 'HKDMYR=X']:
        try:
            h = fetch_hist(y)
            if len(h['v']) < 10: raise ValueError('no data')
            rows.append({'k': 'h:' + y, 'v': h})
        except Exception as e:
            bad.append(y); print(f'hist skip {y}: {type(e).__name__}')
        time.sleep(0.4)
    try:
        for i in range(0, len(rows), 25):
            sb('POST', 'news_meta?on_conflict=k', rows[i:i + 25], 'resolution=merge-duplicates,return=minimal')
        sb('POST', 'news_meta?on_conflict=k', [{'k': 'hist_at', 'v': {'day': day, 'ok': len(rows), 'bad': bad}}], 'resolution=merge-duplicates,return=minimal')
        print('long history uploaded', len(rows), 'skipped', bad)
    except Exception as e:
        print('::warning::long history upload failed:', str(e)[:200])

if __name__ == '__main__':
    main()
    if '--check' not in sys.argv: main_hist()
