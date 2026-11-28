import csv
import io
import unittest
from alliance_dashboard import (CAREER, NAME, POWER, KILLS, ROLE, LEVEL, label,
                                grouped, members_csv, numeric, rankings, summary)

ROWS = [
  {NAME: 'Ana', ROLE:'R4', CAREER:'Tipo 101', POWER:'100', KILLS:'30', LEVEL:'55', 'UID':'123456789012345'},
  {NAME: 'Beto', ROLE:'R3', CAREER:'Tipo 102', POWER:'200', KILLS:'', LEVEL:'60'},
  {NAME: 'Caro', ROLE:'R3', CAREER:'Tipo 101', POWER:'', KILLS:'10', LEVEL:'40'},
]

class DashboardTests(unittest.TestCase):
    def test_numeric_missing_not_zero(self):
        self.assertIsNone(numeric(''))
        self.assertIsNone(numeric('unknown'))
        self.assertEqual(numeric('0'), 0)
        self.assertEqual(numeric('200'), 200)
    def test_summary_coverage(self):
        self.assertEqual(summary(ROWS), {'players':3, 'power':300,'power_known':2,'kills':40,'kills_known':2})
    def test_grouped(self):
        r = grouped(ROWS, ROLE)
        self.assertEqual([(g['group'],g['players']) for g in r],[('R3',2),('R4',1)])
        self.assertEqual(r[0]['average_power'],200)
    def test_local_rankings_not_fabricated(self):
        r, known = rankings(ROWS, POWER)
        self.assertEqual(known,2)
        self.assertEqual([x['player'] for x in r], ['Beto','Ana'])
        self.assertEqual([x['position'] for x in r],[1,2])
    def test_rank_reject_unknown_metric(self):
        with self.assertRaises(ValueError): rankings(ROWS,'UID')
    def test_download_without_uids(self):
        blob = members_csv(ROWS)
        self.assertNotIn(b'123456789012345', blob)
        output = list(csv.DictReader(io.StringIO(blob.decode('utf-8-sig')),delimiter=';'))
        self.assertEqual(len(output),3)
        self.assertNotIn('UID', output[0])
    def test_csv_formula_injection(self):
        output = members_csv([{NAME:'=SUM(1,1)', POWER:100}]).decode('utf-8-sig')
        self.assertIn("'=SUM(1,1)",output)
    def test_pt_and_locales(self):
        self.assertEqual(label('pt','overview'),'Vis\u00e3o geral')
        for code in ('pt','en','tr','zh'): self.assertTrue(label(code,'compare'))
    def test_empty(self):
        self.assertEqual(summary([])['players'],0)
        self.assertEqual(rankings([],POWER),([],0))
        self.assertEqual(grouped([],ROLE),[])

if __name__=='__main__': unittest.main()
