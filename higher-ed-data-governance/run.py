# Loads the three IPEDS CSV files into a SQLite database, runs checks.sql and outcomes.sql,
# and saves the results to data.json for the web page.
# Usage: python run.py <folder with the IPEDS CSVs> <output data.json>
import csv
import json
import sqlite3
import sys

raw_folder, output_file = sys.argv[1], sys.argv[2]
db = sqlite3.connect(':memory:')

# table name -> (CSV file, {database column: CSV column})
TABLES = {
    'directory': ('HD2023.csv', {'unitid': 'UNITID', 'instnm': 'INSTNM', 'sector': 'SECTOR', 'hbcu': 'HBCU'}),
    'retention': ('ef2023d.csv', {'unitid': 'UNITID', 'ret_rate': 'RET_PCF', 'ret_rate_flag': 'XRET_PCF',
                                  'retained': 'RET_NMF', 'cohort_adj': 'RRFTCTA'}),
    'graduation': ('gr2023.csv', {'unitid': 'UNITID', 'grtype': 'GRTYPE', 'total': 'GRTOTLT', 'total_flag': 'XGRTOTLT',
                                  'men': 'GRTOTLM', 'women': 'GRTOTLW'}),
}


def clean(value):
    value = value.strip()
    if value == '':
        return None              # blank in the CSV becomes NULL
    return int(value) if value.lstrip('-').isdigit() else value


for table, (file_name, columns) in TABLES.items():
    db.execute(f'CREATE TABLE {table} ({", ".join(columns)})')
    # utf-8-sig: the files start with a byte-order mark that otherwise ends up in the first header
    with open(f'{raw_folder}/{file_name}', encoding='utf-8-sig', errors='replace') as f:
        reader = csv.DictReader(f)
        reader.fieldnames = [name.strip() for name in reader.fieldnames]
        rows = [[clean(row[csv_col]) for csv_col in columns.values()] for row in reader]
    db.executemany(f'INSERT INTO {table} VALUES ({", ".join("?" * len(columns))})', rows)
    print(f'{table}: {len(rows):,} rows')

for script in ('checks.sql', 'outcomes.sql'):
    db.executescript(open(script).read())


def query(sql):
    cursor = db.execute(sql)
    names = [c[0] for c in cursor.description]
    return [dict(zip(names, row)) for row in cursor]


results = {
    'schools': query('SELECT * FROM school_outcomes ORDER BY name'),
    'checks': query('SELECT * FROM check_results ORDER BY check_no'),
    'imputed': query('SELECT * FROM imputed_values ORDER BY instnm'),
    'hidden': query('SELECT * FROM hidden_values'),
    'institutions_checked': query('SELECT n FROM institutions_checked')[0]['n'],
}
json.dump(results, open(output_file, 'w'), indent=1)
for check in results['checks']:
    print(check)
