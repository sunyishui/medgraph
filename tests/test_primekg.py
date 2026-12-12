"""Synthetic CSV format fixtures only; these are not medical experiments."""
import csv
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from repro.primekg import REQUIRED, stage_csv


class PrimeKGTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root/'fixture.csv'
        self.row = dict(zip(REQUIRED, ('indication','001','drug','TEST_DRUG','DrugBank','002','disease','TEST_DISEASE','MONDO')))

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rows, fields=REQUIRED):
        with self.source.open('w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    def test_duplicates_reciprocals_and_raw_ids(self):
        reverse = dict(self.row)
        for suffix in ('id','type','name','source'):
            reverse['x_'+suffix], reverse['y_'+suffix] = self.row['y_'+suffix], self.row['x_'+suffix]
        self.write([self.row, self.row, reverse])
        report = stage_csv(self.source, self.root/'out')
        self.assertEqual((report['nodes'],report['unique_directed_edges'],report['duplicate_edges']), (2,2,1))
        with sqlite3.connect(self.root/'out/primekg.sqlite') as db:
            self.assertEqual(db.execute("SELECT original_id FROM nodes WHERE type='drug'").fetchone()[0], '001')
            self.assertEqual(db.execute('SELECT DISTINCT predicate FROM edges').fetchone()[0], 'indication')

    def test_invalid_and_conflicting_names(self):
        invalid = dict(self.row, x_id='')
        changed = dict(self.row, x_name='ANOTHER_NAME')
        self.write([self.row, invalid, changed])
        r = stage_csv(self.source,self.root/'out')
        self.assertEqual(r['invalid_rows'],1)
        self.assertEqual(r['missing_values']['x_id'],1)
        self.assertEqual(r['conflicting_node_records'],1)

    def test_prefix_is_explicit_and_output_cannot_be_overwritten(self):
        self.write([self.row,self.row])
        r = stage_csv(self.source,self.root/'out',max_rows=1)
        self.assertTrue(r['truncated'])
        self.assertEqual(r['sample_kind'],'file_prefix')
        with self.assertRaises(FileExistsError):stage_csv(self.source,self.root/'out')

    def test_failed_schema_records_failure(self):
        self.write([],fields=('bad',))
        with self.assertRaises(ValueError):stage_csv(self.source,self.root/'out')
        self.assertEqual(json.loads((self.root/'out/audit.json').read_text())['status'],'failed')

    def test_missing_input_has_no_output(self):
        with self.assertRaises(FileNotFoundError):stage_csv(self.source,self.root/'out')
        self.assertFalse((self.root/'out').exists())
