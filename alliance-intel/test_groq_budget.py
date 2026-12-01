import json
import unittest
from groq_budget import build_tool_messages, RateLimitError, RequestGate, GateError


class BudgetTests(unittest.TestCase):
    def test_compact_context_preserves_all_small_roster_names_and_schema(self):
        rows = [{'Jogador': f'Player {i}', 'Kills': 987654321, 'Total Power': 123456789,
                 'Cargo': 'R4', 'UID': 'private'} for i in range(100)]
        question = 'Divida os jogadores em tres grupos por kills.'
        fields = ('Jogador', 'Kills', 'Total Power', 'Cargo')
        messages = build_tool_messages(rows, fields, {'Kills', 'Total Power'}, question)
        meta = json.loads(messages[1]['content'].split(': ', 1)[1])
        self.assertEqual(meta['row_count'], 100)
        self.assertEqual(len(meta['player_name_hints']), 100)
        self.assertTrue(meta['all_names_listed'])
        self.assertEqual(meta['columns'], list(fields))
        self.assertEqual(meta['categorical_values'], {'Cargo': ['R4']})
        self.assertNotIn('987654321', str(messages))
        self.assertNotIn('private', str(messages))
        self.assertEqual(messages[-1]['content'], question)

    def test_history_is_compact_and_latest_request_preserved(self):
        messages = build_tool_messages([], ('Jogador',), set(), 'next',
                                       [('old', 'X'*100000), ('recent', 'saved result')])
        self.assertNotIn('X'*100, str(messages))
        self.assertIn('previous_groups', str(messages))
        self.assertIn('saved result', str(messages))
        self.assertEqual(messages[-1]['content'], 'next')

    def test_large_roster_is_marked_as_hints_only(self):
        rows = [{'Jogador': '玩家' + str(i) + 'x'*80} for i in range(2000)]
        messages = build_tool_messages(rows, ('Jogador',), set(), 'next')
        meta = json.loads(messages[1]['content'].split(': ', 1)[1])
        self.assertEqual(meta['row_count'], 2000)
        self.assertFalse(meta['all_names_listed'])
        self.assertLess(len(meta['player_name_hints']), 2000)

    def test_429_headers_and_daily_scope(self):
        err = RateLimitError.from_response({'Retry-After': '90.2', 'X-Ratelimit-Remaining-Tokens': '20',
                                            'X-Ratelimit-Remaining-Requests': '3'}, 'Tokens per day (TPD)')
        self.assertEqual((err.seconds, err.scope, err.remaining_tokens, err.remaining_requests), (91, 'TPD', 20, 3))
        self.assertFalse(err.estimated)
        err = RateLimitError.from_response({}, 'limit exceeded')
        self.assertEqual(err.seconds, 60)
        self.assertTrue(err.estimated)

    def test_shared_cooldown_does_not_send_or_charge(self):
        now = [100.0]
        gate = RequestGate(lambda: now[0])
        charged, sent = [], []
        def charge():
            charged.append(1)
            return True
        def send():
            sent.append(1)
            if len(sent) == 1:
                raise RateLimitError(30, 'TPM')
            return 'ok'
        with self.assertRaises(RateLimitError):
            gate.run(send, charge)
        now[0] += 10
        with self.assertRaises(RateLimitError) as error:
            gate.run(send, charge)
        self.assertEqual(error.exception.seconds, 20)
        self.assertEqual((len(sent), len(charged)), (1, 1))
        now[0] += 20
        self.assertEqual(gate.run(send, charge), 'ok')
        self.assertEqual((len(sent), len(charged)), (2, 2))

    def test_busy_and_quota_do_not_send(self):
        gate = RequestGate()
        def forbidden():
            self.fail('network should not be called')
        with self.assertRaisesRegex(GateError, 'LOCAL-QUOTA'):
            gate.run(forbidden, lambda: False)
        gate.lock.acquire()
        try:
            with self.assertRaisesRegex(GateError, 'BUSY'):
                gate.run(forbidden)
        finally:
            gate.lock.release()
        self.assertEqual(gate.run(lambda: 5), 5)


if __name__ == '__main__':
    unittest.main()
