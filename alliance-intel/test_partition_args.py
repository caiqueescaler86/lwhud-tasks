import unittest
from partition_args import normalize_partition_args, PartitionArgsError, run_with_partition_repair

METRICS = {'kills': 'Kills', 'total_power': 'Total Power', 'career_lv': 'Nível profissão', 'hero_power': 'Hero Total Power'}


class PartitionArgumentTests(unittest.TestCase):
    def test_canonical(self):
        self.assertEqual(normalize_partition_args({'groups': 3, 'metric': 'kills', 'leaders': ['QQ', 'Ricky', 'Zero']}, METRICS),
                         (3, 'kills', ['QQ', 'Ricky', 'Zero'], None))

    def test_csv_headers_and_equivalent_types(self):
        for metric in ('Kills', ' KILLS ', 'kill', 'abates', 'total_kills'):
            self.assertEqual(normalize_partition_args({'groups': '3', 'metric': metric, 'leaders': 'QQ, Ricky e Zero', 'include_names': []}, METRICS),
                             (3, 'kills', ['QQ', 'Ricky', 'Zero'], None))
        self.assertEqual(normalize_partition_args({'group_count': 3.0, 'column': 'Nível profissão', 'leaders': None}, METRICS),
                         (3, 'career_lv', [], None))

    def test_does_not_replace_missing_or_invalid_metric(self):
        for metric in (None, 'not a real column', ['kills']):
            with self.subTest(metric=metric), self.assertRaisesRegex(PartitionArgsError, 'PARTITION-METRIC:'):
                normalize_partition_args({'groups': 3, 'metric': metric}, METRICS)

    def test_rejects_conflicting_group_counts(self):
        with self.assertRaisesRegex(PartitionArgsError, 'PARTITION-CONFLICT:'):
            normalize_partition_args({'groups': 3, 'count': 4, 'metric': 'kills'}, METRICS)

    def test_rejects_invalid_sizes_and_leaders(self):
        for args, code in [({'groups': True}, 'GROUPS'), ({'groups': 3.1}, 'GROUPS'),
                           ({'leaders': ['a', 'b']}, 'LEADERS-COUNT'),
                           ({'leaders': ['a', 'A', 'c']}, 'LEADERS-DUPLICATE'),
                           ({'leaders': ['a', '', 'c']}, 'LEADERS-FORMAT'),
                           ({'include_names': ['a', 'a']}, 'SELECTION-DUPLICATE')]:
            with self.subTest(args=args), self.assertRaisesRegex(PartitionArgsError, 'PARTITION-' + code + ':'):
                normalize_partition_args(dict({'groups': 3, 'metric': 'kills'}, **args), METRICS)

    def test_repair_preserves_question_and_is_bounded(self):
        payload = {'messages': [{'role': 'system', 'content': 'Analyze the spreadsheet'}, {'role': 'user', 'content': 'Original request'}]}
        requests = []
        def send(p):
            requests.append(p)
            return {'groups': 3, 'metric': 'invalid' if len(requests) == 1 else 'Kills'}
        answer = run_with_partition_repair(payload, send, lambda a: normalize_partition_args(a, METRICS), lambda: True)
        self.assertEqual(answer, (3, 'kills', [], None))
        self.assertEqual(len(requests), 2)
        self.assertEqual(requests[1]['messages'][-1], payload['messages'][-1])
        self.assertIn('PARTITION-METRIC', requests[1]['messages'][0]['content'])
        self.assertEqual(payload['messages'][0]['content'], 'Analyze the spreadsheet')

    def test_no_retry_without_quota_and_never_third_call(self):
        for allowed, expected in [(False, 1), (True, 2)]:
            sent = []
            def send(p):
                sent.append(p)
                return {'groups': 3, 'metric': 'invalid'}
            with self.assertRaises(PartitionArgsError):
                run_with_partition_repair({'messages': [{'role': 'system', 'content': 'test'}]}, send,
                                          lambda a: normalize_partition_args(a, METRICS), lambda: allowed)
            self.assertEqual(len(sent), expected)

    def test_valid_request_never_charges_retry(self):
        def forbidden():
            self.fail('Unexpected retry')
        result = run_with_partition_repair({'messages': [{'role': 'system', 'content': 'test'}]},
                                           lambda p: {'groups': 3, 'metric': 'Kills'},
                                           lambda a: normalize_partition_args(a, METRICS), forbidden)
        self.assertEqual(result, (3, 'kills', [], None))


if __name__ == '__main__':
    unittest.main()
