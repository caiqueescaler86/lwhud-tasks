"""Offline regression tests: no Streamlit, Supabase or network required."""
import csv
import io
import unittest
from datetime import datetime, timezone, timedelta

from golden_tasks_web import (
    BRASILIA, LABELS, csv_export, label, normalize_golden_tasks,
    task_cutoff, task_display,
)


class GoldenTasksTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
        self.valid = {
            "server": 1513, "level": 6, "x": 512, "y": 118,
            "steals_used": 1, "steals_max": 3,
            "task_status": "unknown", "observed_at": "2026-11-29T11:00:00+00:00",
            "player_uid": "1695615972099", "task_uid": "1234567890",
        }

    def test_no_upgrade(self):
        self.assertIsNone(normalize_golden_tasks({"players": []}, self.now))

    def test_filters_home_server_and_level(self):
        records = [dict(self.valid), dict(self.valid, server=1512),
                   dict(self.valid, level=4, x=513)]
        rows = normalize_golden_tasks({"golden_tasks": records}, self.now)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["server"], 1513)

    def test_exhausted_and_duplicates(self):
        old = dict(self.valid, observed_at="2026-11-29T10:00:00+00:00")
        new = dict(self.valid, steals_used=2)
        exhausted = dict(self.valid, x=700, steals_used=3)
        rows = normalize_golden_tasks({"golden_tasks": [old, new, exhausted]}, self.now)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["steals_used"], 2)

    def test_reset_23_brasilia(self):
        before = datetime(2026,11,29,1,59,59,tzinfo=timezone.utc)
        after = datetime(2026,11,29,2,0,0,tzinfo=timezone.utc)
        self.assertEqual(task_cutoff(before), datetime(2026,11,28,2,tzinfo=timezone.utc))
        self.assertEqual(task_cutoff(after), datetime(2026,11,29,2,tzinfo=timezone.utc))
        stale = dict(self.valid, observed_at="2026-11-28T01:59:59+00:00")
        self.assertEqual(normalize_golden_tasks({"golden_tasks":[stale]}, self.now), [])

    def test_unknown_never_claims_loot_ready(self):
        rows = normalize_golden_tasks({"golden_tasks":[self.valid]}, self.now)
        self.assertEqual(rows[0]["status_key"], "seen")
        self.assertEqual(task_display(rows[0], "pt")["Status"], "Visto na navegação")

    def test_known_ready_time_updates_status(self):
        task = dict(self.valid, task_status="Ainda não pronta",
                    ready_at_utc="2026-11-29T11:30:00Z")
        rows = normalize_golden_tasks({"golden_tasks":[task]}, self.now)
        self.assertEqual(rows[0]["status_key"], "available")

    def test_no_uid_in_display_or_csv(self):
        rows = normalize_golden_tasks({"golden_tasks":[self.valid]}, self.now)
        output = csv_export(rows, "pt").decode("utf-8-sig")
        self.assertNotIn("1695615972099", output)
        self.assertNotIn("1234567890", output)
        self.assertNotIn("UID", output)
        parsed = list(csv.DictReader(io.StringIO(output), delimiter=";"))
        self.assertEqual(parsed[0]["Coordenadas"], "X512 Y118")

    def test_invalid_payload_and_languages(self):
        with self.assertRaises(ValueError):
            normalize_golden_tasks({"golden_tasks": [{}] * 257}, self.now)
        for lang in ("pt","en","zh","tr"):
            self.assertEqual(len(LABELS[lang]), len(LABELS["pt"]))
            self.assertTrue(label(lang, "module"))
            self.assertTrue(task_display(
                normalize_golden_tasks({"golden_tasks": [self.valid]}, self.now)[0], lang
            )["Status"])

    def test_all_179_tasks_are_accepted(self):
        rows=normalize_golden_tasks({"golden_tasks":[dict(self.valid,x=i) for i in range(179)]},self.now)
        self.assertEqual(len(rows),179)

    def test_failed_empty_cache_is_not_reported_as_no_tasks(self):
        from golden_tasks_web import show_golden_tasks
        class UI:
            def __init__(self): self.infos=[]; self.warnings=[]
            def subheader(self,*args): pass
            def caption(self,*args): pass
            def info(self,value): self.infos.append(value)
            def warning(self,value): self.warnings.append(value)
        ui=UI()
        show_golden_tasks(ui,{"golden_tasks":[]},"pt",stale=True,reason="ALLIANCE-TIMEOUT")
        self.assertEqual(ui.infos,[])
        self.assertIn(label("pt","stale_empty"),ui.warnings)

    def test_unknown_stale_and_future(self):
        future = dict(self.valid, observed_at="2026-11-29T14:00:00+00:00")
        stale = dict(self.valid, observed_at="2026-11-28T00:00:00+00:00")
        self.assertEqual(normalize_golden_tasks({"golden_tasks": [future, stale]}, self.now), [])


if __name__ == "__main__":
    unittest.main()
