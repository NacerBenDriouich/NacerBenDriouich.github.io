"""Build the cleaned dataset and data quality log for the higher-ed data governance portfolio page.
Usage: build.py RAW_DIR OUT_JSON
Sources: IPEDS 2023 collection, NCES: HD2023 (directory), EF2023D (fall 2023 retention of fall 2022 cohort),
GR2023 (graduation rates for the fall 2017 first-time, full-time bachelor's-seeking cohort)."""
import csv, json, sys
from collections import defaultdict

RAW, OUT = sys.argv[1], sys.argv[2]
SCHOOLS = ['131520', '131496', '131469', '131159', '131283', '131450', '131399', '131876',
           '232186', '163286', '162007', '232706']
SHORT = {'131520': 'Howard', '131496': 'Georgetown', '131469': 'George Washington', '131159': 'American',
         '131283': 'Catholic', '131450': 'Gallaudet', '131399': 'UDC', '131876': 'Trinity Washington',
         '232186': 'George Mason', '163286': 'UMD College Park', '162007': 'Bowie State', '232706': 'Marymount'}
SMALL_CELL = 10  # suppress any rate whose denominator is under 10 students


def read(name):
    with open(f'{RAW}/{name}', encoding='utf-8-sig', errors='replace') as f:
        for r in csv.DictReader(f):
            yield {k.strip(): (v or '').strip() for k, v in r.items()}


def num(v):
    return int(v) if v not in ('', '.') else None


hd = {r['UNITID']: r for r in read('HD2023.csv')}
ret = {r['UNITID']: r for r in read('ef2023d.csv')}
gr = defaultdict(dict)
for r in read('gr2023.csv'):
    gr[r['UNITID']][r['GRTYPE']] = r

# Bachelor's-seeking cohort rows: 8 adjusted cohort, 12 completers within 150% (6 yrs), 13/14/15 completed in 4/5/6 yrs
COH, C150, C4, C5, C6 = '8', '12', '13', '14', '15'

issues = []  # every rule failure, nationwide
checked = defaultdict(int)


def log(rule, unitid, detail):
    issues.append({'rule': rule, 'unitid': unitid, 'name': hd.get(unitid, {}).get('INSTNM', '?'), 'detail': detail})


for u, rows in gr.items():
    if COH not in rows:
        continue
    t = {k: num(rows[k]['GRTOTLT']) if k in rows else None for k in (COH, C150, C4, C5, C6)}
    if not t[COH]:
        continue
    # DQ-1 completers can never exceed the cohort
    checked['DQ-1'] += 1
    if t[C150] is not None and t[C150] > t[COH]:
        log('DQ-1', u, f'{t[C150]} completers > cohort of {t[COH]}')
    # DQ-2 completers by time-to-degree must add up to completers within 150%
    if None not in (t[C150], t[C4], t[C5], t[C6]):
        checked['DQ-2'] += 1
        if t[C4] + t[C5] + t[C6] != t[C150]:
            log('DQ-2', u, f'4yr {t[C4]} + 5yr {t[C5]} + 6yr {t[C6]} = {t[C4]+t[C5]+t[C6]}, reported total {t[C150]}')
    # DQ-3 men + women must equal the total cohort
    m, w = num(rows[COH]['GRTOTLM']), num(rows[COH]['GRTOTLW'])
    if m is not None and w is not None:
        checked['DQ-3'] += 1
        if m + w != t[COH]:
            log('DQ-3', u, f'men {m} + women {w} = {m+w}, cohort {t[COH]}')
    # DQ-4 every graduation-rate value must be institution-reported (flag R), not imputed
    checked['DQ-4'] += 1
    bad = sorted({(k, rows[k]['XGRTOTLT']) for k in rows if rows[k]['XGRTOTLT'] not in ('R', 'Z', 'A')})
    if bad:
        log('DQ-4', u, f'{len(bad)} graduation-rate line(s) flagged P (imputed from prior-year data)')

# DQ-7 referential integrity: every institution in the outcome files must exist in the directory file
for name, ids in (('graduation', set(gr)), ('retention', set(ret))):
    checked['DQ-7'] += len(ids)
    for u in ids - set(hd):
        log('DQ-7', u, f'in {name} file but missing from directory')

for u, r in ret.items():
    # DQ-4 also applies to the retention rate itself
    if r.get('XRET_PCF') not in ('R', 'Z', 'A', None):
        checked['DQ-4'] += 1
        log('DQ-4', u, f'retention rate flagged {r["XRET_PCF"]} (imputed from prior-year data)')
    elif r.get('XRET_PCF') == 'R':
        checked['DQ-4'] += 1
    pub, n, d = num(r.get('RET_PCF', '')), num(r.get('RET_NMF', '')), num(r.get('RRFTCTA', ''))
    if pub is None or not d:
        continue
    # DQ-5 published retention rate must match numerator / denominator
    checked['DQ-5'] += 1
    calc = round(100 * n / d) if n is not None else None
    if calc is None or abs(calc - pub) > 1:
        log('DQ-5', u, f'published {pub}%, recomputed {calc}% ({n}/{d})')
    # DQ-6 rate must be between 0 and 100
    checked['DQ-6'] += 1
    if not 0 <= pub <= 100:
        log('DQ-6', u, f'retention rate {pub}% out of range')


def rate(n, d):
    if n is None or d is None or d < SMALL_CELL:
        return None
    return round(100 * n / d, 1)


schools = []
suppressed = []
for u in SCHOOLS:
    h, g, r = hd[u], gr[u], ret.get(u, {})
    coh, c150 = num(g[COH]['GRTOTLT']), num(g[C150]['GRTOTLT'])
    sub = {}
    for label, col in (('men', 'GRTOTLM'), ('women', 'GRTOTLW'), ('black', 'GRBKAAT'), ('hispanic', 'GRHISPT'), ('white', 'GRWHITT')):
        d, n = num(g[COH][col]), num(g[C150][col])
        sub[label] = rate(n, d)
        if d is not None and d < SMALL_CELL:
            suppressed.append(f'{SHORT[u]}: {label} (cohort of {d})')
    schools.append({
        'unitid': u, 'name': h['INSTNM'], 'short': SHORT[u], 'state': h['STABBR'],
        'control': 'Public' if h['SECTOR'] == '1' else 'Private nonprofit', 'hbcu': h['HBCU'] == '1',
        'cohort': coh, 'grad6': rate(c150, coh), 'grad4': rate(num(g[C4]['GRTOTLT']), coh),
        'retention': num(r.get('RET_PCF', '')), 'ret_cohort': num(r.get('RRFTCTA', '')), 'sub': sub,
    })

by_rule = defaultdict(list)
for i in issues:
    by_rule[i['rule']].append(i)
out = {
    'schools': schools,
    'dq': {k: {'checked': checked[k], 'failed': len(by_rule[k]),
               'examples': by_rule[k][:10]} for k in sorted(checked)},
    'local_failures': [i for i in issues if i['unitid'] in SCHOOLS],
    'suppressed': suppressed,
    'institutions_checked': len({u for u in gr if COH in gr[u]} | set(ret)),
}
json.dump(out, open(OUT, 'w'), indent=1)
for k, v in out['dq'].items():
    print(k, v['checked'], v['failed'], [e['name'][:30] + ': ' + e['detail'] for e in v['examples'][:2]])
print('local failures', out['local_failures'])
print('suppressed', suppressed)
for s in schools:
    print(s['short'].ljust(18), s['cohort'], s['grad4'], s['grad6'], s['retention'], s['sub'])
