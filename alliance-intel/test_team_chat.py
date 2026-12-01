"""Offline regression tests of actual user prompts and stored team membership."""
import unittest
from team_chat import build_teams, handle_team_question, is_creation, requested_count, chosen_metric

PROMPT = 'DIVide os jodores em 3 grupos. QQ, Ricky e Zero são os lideres. Agrupe os demais por quantidade de kills para balancear os times'
FOLLOWUP = 'qual a quantidade média de kill de cada time?'


def fixture():
    names=['QQnotCal','RickyL168','ZΞRΩ'] + [f'Player {i}' for i in range(97)]
    return [dict(Jogador=n,Kills=str((i+1)*1000000), **{'Total Power':str((101-i)*1000000)}) for i,n in enumerate(names)]


class TeamChatTests(unittest.TestCase):
    def test_exact_user_prompt_and_followup(self):
        rows=fixture()
        answer,state=handle_team_question(rows,PROMPT)
        self.assertEqual(state['metric'],'kills')
        self.assertEqual(state['leaders'],['QQnotCal','RickyL168','ZΞRΩ'])
        self.assertEqual([len(g) for g in state['groups']],[34,33,33])
        self.assertEqual(len({p['name'] for g in state['groups'] for p in g}),100)
        for leader,group in zip(state['leaders'],state['groups']):
            self.assertIn(leader,[p['name'] for p in group])
        self.assertIn('Média Kills',answer)
        totals=[sum(p['values']['kills'] for p in g) for g in state['groups']]
        self.assertLess(max(totals)-min(totals),3000000)
        followup,reused=handle_team_question([],FOLLOWUP,state)
        self.assertIs(reused,state)
        self.assertIn('Mesma divisão anterior',followup)
        self.assertEqual(followup.count('Média Kills'),3)
        self.assertNotIn('•',followup)
        self.assertIn('RickyL168',followup)

    def test_no_previous_teams(self):
        answer,state=handle_team_question(fixture(),FOLLOWUP)
        self.assertIsNone(state)
        self.assertIn('Nenhuma divisão salva',answer)

    def test_missing_and_zero(self):
        rows=fixture()[:6]
        rows[0]['Kills']='0'; rows[3]['Kills']=''
        state=build_teams(rows,3,'kills',['QQ','Ricky','Zero'])
        values=[p['values']['kills'] for g in state['groups'] for p in g]
        self.assertEqual(len(values),6)
        self.assertIn(None,values)
        self.assertIn(0,values)

    def test_ambiguous_leader_is_not_guessed(self):
        rows=fixture(); rows.append(dict(Jogador='QQother',Kills='5'))
        answer,state=handle_team_question(rows,PROMPT)
        self.assertIsNone(state)
        self.assertIn('ambíguo: QQ',answer)

    def test_leader_count_and_ordinary_questions(self):
        answer,state=handle_team_question(fixture(),'Divida em 3 equipes. QQ e Ricky são os líderes. Por kills.')
        self.assertIsNone(state)
        self.assertIn('um líder por equipe',answer)
        self.assertIsNone(handle_team_question(fixture(),'Média de kills da NWG?'))
        self.assertIsNone(handle_team_question(fixture(),'Quantos War Leaders existem?'))
        self.assertFalse(is_creation(FOLLOWUP))

    def test_count_and_languages(self):
        self.assertEqual(requested_count('divide em três grupos'),3)
        self.assertEqual(chosen_metric('balance teams by hero power'),'hero_power')
        for lang,q in [('en','Create 3 teams by kills'),('zh','分成3队，按击杀平衡'),('tr','3 takim oluştur')]:
            answer,state=handle_team_question(fixture(),q,language=lang)
            self.assertEqual(len(state['groups']),3)
            self.assertTrue(answer)

if __name__ == '__main__': unittest.main()
