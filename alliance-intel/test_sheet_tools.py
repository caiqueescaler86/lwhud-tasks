import csv
import io
import json
import unittest
from sheet_chat import SheetChatError
from sheet_tools import configure_tools, execute_response, query_table

FIELDS = ('Jogador','Kills','Total Power','Cargo')


def fixture():
    names = ['QQnotCal','RickyL168','ZΞRΩ']+[f'Player {i}' for i in range(97)]
    return [{'Jogador':n,'Kills':(i+1)*1000000,'Total Power':(101-i)*1000000,'Cargo':'R4' if i<3 else 'R3'} for i,n in enumerate(names)]


def call(name,args,content='ignored invented names'):
    return {'choices':[{'finish_reason':'tool_calls','message':{'content':content,'tool_calls':[{'function':{'name':name,'arguments':json.dumps(args)}}]}}]}


class ToolTests(unittest.TestCase):
    def test_partition_uses_real_names_and_all_rows(self):
        rows=fixture()
        text,state=execute_response(call('partition_rows',{'groups':3,'metric':'kills','leaders':['QQ','Ricky','Zero']}),rows,FIELDS,None,'pt')
        groups=state['groups']
        self.assertEqual([len(g) for g in groups],[34,33,33])
        assigned=[p['name'] for g in groups for p in g]
        self.assertCountEqual(assigned,[r['Jogador'] for r in rows])
        self.assertEqual(state['leaders'],['QQnotCal','RickyL168','ZΞRΩ'])
        for leader,g in zip(state['leaders'],groups):
            self.assertIn(leader,[p['name'] for p in g])
        totals=[sum(p['values']['kills'] for p in g) for g in groups]
        self.assertEqual(sum(totals),sum(r['Kills'] for r in rows))
        self.assertLess(max(totals)-min(totals),3000000)
        self.assertIn('100/100',text)
        self.assertNotIn('invented',text)

    def test_equivalent_model_arguments_preserve_all_players(self):
        rows=fixture()
        result,state=execute_response(call('partition_rows', {
            'groups':'3', 'metric':'Kills', 'leaders':'QQ, Ricky e Zero', 'include_names':[]
        }),rows,FIELDS,None,'pt')
        self.assertEqual(state['metric'],'kills')
        self.assertEqual(state['leaders'],['QQnotCal','RickyL168','ZΞRΩ'])
        self.assertCountEqual([p['name'] for g in state['groups'] for p in g],
                              [r['Jogador'] for r in rows])
        self.assertIn('100/100',result)

    def test_followup_queries_saved_assignment(self):
        rows=fixture()
        _,state=execute_response(call('partition_rows',{'groups':3,'metric':'kills'}),rows,FIELDS,None,'pt')
        result,same=execute_response(call('query_table',{'sql':'SELECT team, count(*) AS members, sum("Kills") AS total, avg("Kills") AS mean FROM previous_groups GROUP BY team ORDER BY team'}),[],FIELDS,state,'pt')
        parsed=list(csv.DictReader(io.StringIO(result.split('\n',1)[1])))
        self.assertEqual(len(parsed),3)
        self.assertEqual(sum(int(r['members']) for r in parsed),100)
        self.assertEqual(sum(float(r['total']) for r in parsed),sum(r['Kills'] for r in rows))
        self.assertIs(same,state)

    def test_general_query(self):
        text=query_table(fixture(),FIELDS,None,'SELECT "Cargo", COUNT(*), AVG("Kills") FROM players GROUP BY "Cargo"')
        self.assertIn('R4,3,2000000.0',text)

    def test_unknown_and_duplicate_players_rejected(self):
        with self.assertRaises(SheetChatError):
            execute_response(call('partition_rows',{'groups':3,'metric':'kills','leaders':['QQ','Ricky','Nonexistent']}),fixture(),FIELDS,None,'pt')
        with self.assertRaises(SheetChatError):
            execute_response(call('partition_rows',{'groups':3,'metric':'kills'}),fixture()+fixture()[:1],FIELDS,None,'pt')

    def test_read_only_sql_and_source_validation(self):
        for sql in ('DELETE FROM players','SELECT * FROM sqlite_master','SELECT load_extension("x") FROM players','SELECT 42','SELECT * FROM previous_groups','SELECT * FROM players; DELETE FROM players','WITH RECURSIVE t(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM t) SELECT * FROM t'):
            with self.subTest(sql=sql),self.assertRaises(SheetChatError):
                query_table(fixture(),FIELDS,None,sql)

    def test_model_text_is_not_a_calculated_answer(self):
        with self.assertRaisesRegex(SheetChatError,'MODEL-CALCULATION-NOT-EXECUTED'):
            execute_response({'choices':[{'message':{'content':'invented list'}}]},fixture(),FIELDS,None,'pt')
        with self.assertRaisesRegex(SheetChatError,'MODEL-TOOL-TRUNCATED'):
            execute_response({'choices':[{'finish_reason':'length','message':{}}]},fixture(),FIELDS,None,'pt')

    def test_generic_tool_payload(self):
        payload=configure_tools({'messages':[{'role':'system','content':'Analyst'}]},FIELDS,None)
        self.assertEqual(payload['tool_choice'],'required')
        self.assertEqual(len(payload['tools']),3)
        self.assertNotIn('QQ',str(payload))
        self.assertNotIn('Ricky',str(payload))

if __name__=='__main__': unittest.main()
