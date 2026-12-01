import csv
import io
import unittest
from sheet_chat import (build_messages, read_answer, SheetChatError, MAX_INPUT_BYTES,
                        TruncatedAnswer, build_payload, completion_budget)

FIELDS = ('Jogador', 'Kills', 'Total Power')


class SheetChatTests(unittest.TestCase):
    def test_full_table_and_original_request(self):
        rows = [{'Jogador': f'Player {i}', 'Kills': str(i), 'Total Power': 0, 'UID': 'private'} for i in range(100)]
        question = 'Divida os jogadores por kills, com QQ e Ricky como lideres.'
        messages = build_messages(rows, FIELDS, question)
        table = list(csv.DictReader(io.StringIO(messages[1]['content'].split('\n',1)[1])))
        self.assertEqual(len(table), 100)
        self.assertEqual(table[99]['Kills'], '99')
        self.assertEqual(table[0]['Total Power'], '0')
        self.assertNotIn('private', messages[1]['content'])
        self.assertEqual(messages[-1]['content'], question)

    def test_history_includes_actual_previous_response(self):
        messages = build_messages([], FIELDS, 'media por equipe?', [('divida', 'Equipe A: QQ')])
        self.assertEqual(messages[-3:], [{'role':'user','content':'divida'}, {'role':'assistant','content':'Equipe A: QQ'}, {'role':'user','content':'media por equipe?'}])

    def test_csv_escapes_and_redacts_private_ids(self):
        rows = [{'Jogador':'A, B\nC 1234567890123456', 'Kills':None}]
        messages = build_messages(rows,FIELDS,'listar')
        table = list(csv.DictReader(io.StringIO(messages[1]['content'].split('\n',1)[1])))
        self.assertEqual(table[0]['Jogador'],'A, B C [redacted identifier]')
        self.assertEqual(table[0]['Kills'],'')

    def test_oversized_table_does_not_silently_drop_rows(self):
        with self.assertRaisesRegex(SheetChatError,'SHEET-CONTEXT-TOO-LARGE'):
            build_messages([{'Jogador':'X'*MAX_INPUT_BYTES}],FIELDS,'listar')

    def test_incomplete_answer_is_not_presented_as_success(self):
        with self.assertRaisesRegex(SheetChatError,'MODEL-OUTPUT-TRUNCATED'):
            read_answer({'choices':[{'finish_reason':'length','message':{'content':'partial'}}]})
        self.assertEqual(read_answer({'choices':[{'finish_reason':'stop','message':{'content':'Resposta'}}]}),'Resposta')

    def test_gpt_oss_uses_larger_budget_and_low_reasoning(self):
        for model in ('openai/gpt-oss-20b','openai/gpt-oss-120b'):
            payload = build_payload(model, [])
            self.assertEqual(payload['max_completion_tokens'],6144)
            self.assertEqual(payload['reasoning_effort'],'low')
            self.assertFalse(payload['include_reasoning'])
            self.assertNotIn('reasoning_format',payload)
        payload=build_payload('qwen/qwen3.8-27b',[])
        self.assertEqual(payload['reasoning_format'],'hidden')
        self.assertNotIn('include_reasoning',payload)

    def test_budget_is_bounded_and_configurable(self):
        self.assertEqual(completion_budget(''),6144)
        self.assertEqual(completion_budget('8192'),8192)
        self.assertEqual(completion_budget('999999'),16384)
        self.assertEqual(completion_budget('128'),512)

    def test_truncated_response_preserves_public_partial_and_usage(self):
        data={'choices':[{'finish_reason':'length','message':{'content':'Equipe A 1234567890123456','reasoning':'PRIVATE_REASONING'}}],
              'usage':{'completion_tokens':6144,'completion_tokens_details':{'reasoning_tokens':4000}}}
        with self.assertRaises(TruncatedAnswer) as caught:
            read_answer(data)
        self.assertEqual(caught.exception.partial,'Equipe A [redacted identifier]')
        self.assertEqual(caught.exception.completion_tokens,6144)
        self.assertEqual(caught.exception.reasoning_tokens,4000)
        self.assertNotIn('PRIVATE_REASONING',caught.exception.partial)
        with self.assertRaises(TruncatedAnswer) as empty:
            read_answer({'choices':[{'finish_reason':'length','message':{'content':None}}]})
        self.assertEqual(empty.exception.partial,'')

    def test_bounded_history_keeps_latest_complete_turns(self):
        history = [(f'q{i}', f'a{i}') for i in range(12)]
        messages = build_messages([],FIELDS,'new',history)
        self.assertEqual(len(messages),19)
        self.assertEqual(messages[2]['content'],'q4')
        self.assertEqual(messages[-2]['content'],'a11')


if __name__ == '__main__':
    unittest.main()
