"""Holt Kerzen von Twelve Data für Polaris.

Läuft als GitHub Action. Der Key kommt aus dem Repo-Secret TWELVEDATA_KEY.
Ergebnis: kerzen/<SYMBOL>_<intervall>.json mit kompakten Zeilen [zeit_s, open, high, low, close].
"""
import json, os, sys, time, urllib.parse, urllib.request
from pathlib import Path

KEY = os.environ.get('TWELVEDATA_KEY', '').strip()
OUT = Path('kerzen')
FX = ['EURUSD', 'GBPUSD', 'AUDUSD', 'NZDUSD', 'USDJPY', 'USDCAD', 'USDCHF',
      'EURJPY', 'GBPJPY', 'AUDJPY', 'NZDJPY', 'CADJPY', 'CHFJPY',
      'EURGBP', 'EURAUD', 'EURCAD', 'EURCHF', 'EURNZD',
      'GBPAUD', 'GBPCAD', 'GBPCHF', 'GBPNZD',
      'AUDCAD', 'AUDCHF', 'AUDNZD', 'NZDCAD', 'NZDCHF', 'CADCHF']
EXTRA = ['XAU/USD', 'XAG/USD', 'WTI/USD']
TFS = {'1week': 600, '1day': 1500, '4h': 2000}
GAP = 8.2  # kostenloser Plan: 8 Abrufe pro Minute


def liste():
    p = OUT / '_liste.json'
    syms = [s[:3] + '/' + s[3:] for s in FX] + EXTRA
    tfs = dict(TFS)
    if p.exists():
        try:
            j = json.loads(p.read_text())
            for s in j.get('symbole', []):
                s = s.upper().strip()
                if '/' not in s and len(s) == 6:
                    s = s[:3] + '/' + s[3:]
                if s and s not in syms:
                    syms.append(s)
        except Exception as e:
            print('Liste unlesbar:', e)
    return syms, tfs


def hole(sym, iv, n):
    q = urllib.parse.urlencode({'symbol': sym, 'interval': iv, 'outputsize': n, 'order': 'ASC',
                                'timezone': 'UTC', 'apikey': KEY})
    with urllib.request.urlopen('https://api.twelvedata.com/time_series?' + q, timeout=40) as r:
        return json.loads(r.read().decode())


def main():
    if not KEY:
        print('Kein TWELVEDATA_KEY gesetzt, nichts zu tun.')
        return 0
    OUT.mkdir(exist_ok=True)
    syms, tfs = liste()
    ok = fehler = 0
    for sym in syms:
        for iv, n in tfs.items():
            t0 = time.time()
            try:
                j = hole(sym, iv, n)
            except Exception as e:
                print(sym, iv, 'Fehler:', e); fehler += 1; j = None
            if j and j.get('status') != 'error' and isinstance(j.get('values'), list):
                rows = []
                for v in j['values']:
                    d = str(v['datetime'])
                    ts = time.strptime(d if len(d) > 10 else d + ' 00:00:00', '%Y-%m-%d %H:%M:%S')
                    import calendar
                    rows.append([calendar.timegm(ts), *[round(float(v[k]), 6) for k in ('open', 'high', 'low', 'close')]])
                name = sym.replace('/', '').upper() + '_' + iv + '.json'
                (OUT / name).write_text(json.dumps({'sym': sym, 'iv': iv, 'at': int(time.time()), 'rows': rows}, separators=(',', ':')))
                ok += 1
            elif j:
                print(sym, iv, j.get('message')); fehler += 1
                if 'credits' in str(j.get('message', '')).lower():
                    print('Tageskontingent aufgebraucht, Abbruch.'); break
            dt = time.time() - t0
            if dt < GAP:
                time.sleep(GAP - dt)
    (OUT / '_stand.json').write_text(json.dumps({'at': int(time.time()), 'ok': ok, 'fehler': fehler}))
    print('Fertig:', ok, 'Dateien,', fehler, 'Fehler')
    return 0


if __name__ == '__main__':
    sys.exit(main())
