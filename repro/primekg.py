"""Disk-backed PrimeKG audit/staging. Does not infer clinical evidence or CUIs.
All tests use explicit format fixtures; real input must be supplied separately.
"""
import csv
import hashlib
import json
import sqlite3
import time
from collections import Counter
from pathlib import Path

REQUIRED = ('relation', 'x_id', 'x_type', 'x_name', 'x_source',
            'y_id', 'y_type', 'y_name', 'y_source')


def identity(row, side):
    # Original IDs are strings: no float conversion or invented ontology prefixes.
    return json.dumps([row[side+'_source'], row[side+'_type'], row[side+'_id']],
                      ensure_ascii=False, separators=(',', ':'))


def stage_csv(source, destination, *, max_rows=None, progress_every=100000):
    """Exact streaming audit; SQLite stores identities and directed edge keys.
    New destination required. A failed run retains status=incomplete and cannot
    be mistaken for an audited graph. Rerun into a fresh destination.
    max_rows bounds inspected rows, not node count or a representative sample.
    """
    source, destination = Path(source), Path(destination)
    if not source.is_file():
        raise FileNotFoundError(str(source))
    if max_rows is not None and max_rows < 1:
        raise ValueError('max_rows must be positive')
    if progress_every < 1:
        raise ValueError('progress_every must be positive')
    destination.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    report = dict(status='incomplete', input=str(source.resolve()), bytes=source.stat().st_size,
                  rows=0, valid_rows=0, invalid_rows=0, duplicate_edges=0,
                  conflicting_node_records=0, max_rows=max_rows, sample_kind='file_prefix' if max_rows else 'full_file',
                  clinical_evidence=False, cui_mapping_performed=False)
    missing, relations, types, sources = Counter(), Counter(), Counter(), Counter()
    database = destination/'primekg.sqlite'
    db = sqlite3.connect(database)
    db.executescript('''
    CREATE TABLE nodes(id TEXT PRIMARY KEY, name TEXT, type TEXT, source TEXT, original_id TEXT);
    CREATE TABLE node_variants(id TEXT, name TEXT, PRIMARY KEY(id,name));
    CREATE TABLE edges(id TEXT PRIMARY KEY, source TEXT, target TEXT, predicate TEXT, raw_json TEXT, row_number INTEGER);
    CREATE INDEX edge_source ON edges(source);
    CREATE INDEX edge_target ON edges(target);
    ''')
    def save():
        report.update(missing_values=dict(missing), relation_counts=dict(relations),
                      endpoint_occurrences_by_type=dict(types), endpoint_occurrences_by_source=dict(sources),
                      elapsed_seconds=time.perf_counter()-start)
        (destination/'audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    save()
    try:
        with source.open(encoding='utf-8-sig', newline='') as stream:
            reader = csv.DictReader(stream)
            fields = reader.fieldnames or []
            if len(set(fields)) != len(fields) or not set(REQUIRED) <= set(fields):
                raise ValueError('Missing or duplicate CSV columns: '+repr(fields))
            report['columns'] = fields
            for number, raw in enumerate(reader, 1):
                if max_rows and number > max_rows:
                    report['truncated'] = True
                    break
                report['rows'] += 1
                # Whitespace cleaning is recorded through retention of raw_json.
                row = {k: (v.strip() if isinstance(v, str) else v) for k, v in raw.items()}
                absent = [key for key in REQUIRED if not row.get(key)]
                missing.update(absent)
                if absent or None in raw or any(v is None for v in raw.values()):
                    report['invalid_rows'] += 1
                    continue
                report['valid_rows'] += 1
                for side in ('x', 'y'):
                    nid = identity(row, side)
                    values = (nid, row[side+'_name'], row[side+'_type'], row[side+'_source'], row[side+'_id'])
                    db.execute('INSERT OR IGNORE INTO nodes VALUES (?,?,?,?,?)', values)
                    previous = db.execute('SELECT name FROM nodes WHERE id=?', (nid,)).fetchone()[0]
                    if previous != values[1]:
                        report['conflicting_node_records'] += 1
                    db.execute('INSERT OR IGNORE INTO node_variants VALUES (?,?)', (nid, values[1]))
                    types[values[2]] += 1
                    sources[values[3]] += 1
                a, b, predicate = identity(row, 'x'), identity(row, 'y'), row['relation']
                eid = hashlib.sha256(json.dumps([a, predicate, b], ensure_ascii=False).encode()).hexdigest()
                inserted = db.execute('INSERT OR IGNORE INTO edges VALUES (?,?,?,?,?,?)',
                    (eid, a, b, predicate, json.dumps(raw, ensure_ascii=False), number)).rowcount
                if not inserted:
                    report['duplicate_edges'] += 1
                relations[predicate] += 1
                if number % progress_every == 0:
                    db.commit()
                    save()
                    print(json.dumps({'processed_rows': number, 'seconds': time.perf_counter()-start}), flush=True)
        db.commit()
        report.update(status='audited', nodes=db.execute('SELECT count(*) FROM nodes').fetchone()[0],
                      unique_directed_edges=db.execute('SELECT count(*) FROM edges').fetchone()[0],
                      truncated=report.get('truncated', False), sqlite_bytes=database.stat().st_size,
                      duplicate_definition='same directed source/predicate/target; reciprocal edges retained')
        save()
    except Exception as exc:
        db.rollback()
        report.update(status='failed', error=type(exc).__name__+': '+str(exc))
        save()
        raise
    finally:
        db.close()
    return report
