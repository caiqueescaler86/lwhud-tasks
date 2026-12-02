import unittest
from datetime import datetime, timedelta, timezone
from s5_bases_web import normalize, validate, labels, AllianceReadError

NOW = datetime(2026,12,2,12,tzinfo=timezone.utc)
BASE = dict(name='Example',alliance='NWG',home_server='1512',map_server='8182',
            x='559',y='149',skin=10011,variant=10007,expires_ms='1797822279814',
            observed_at=NOW.isoformat(),uid='private')


class S5WebTests(unittest.TestCase):
    def test_correct_servers_and_no_uid(self):
        rows=normalize(dict(version=1,bases=[BASE]),NOW)
        self.assertEqual(len(rows),1)
        self.assertEqual((rows[0]['home'],rows[0]['map_id'],rows[0]['x'],rows[0]['y']),(1512,8182,559,149))
        self.assertNotIn('uid',rows[0])
        self.assertNotIn('private',str(rows))

    def test_old_expired_unknown_and_invalid_excluded(self):
        for changes in ({'observed_at':(NOW-timedelta(hours=25)).isoformat()},
                        {'observed_at':(NOW+timedelta(minutes=6)).isoformat()},
                        {'expires_ms':str(int(NOW.timestamp()*1000))},
                        {'variant':10006},{'skin':10019},{'x':'1000'},{'map_server':'0'}):
            self.assertEqual(normalize(dict(version=1,bases=[dict(BASE,**changes)]),NOW),[])

    def test_response_limit_and_labels(self):
        with self.assertRaises(AllianceReadError):
            validate(dict(version=1,bases=[BASE]*257))
        with self.assertRaises(AllianceReadError):
            validate(dict(version=2,bases=[]))
        for language in ('pt','en','tr','zh'):
            self.assertEqual(len(labels(language)),19)

if __name__=='__main__': unittest.main()
