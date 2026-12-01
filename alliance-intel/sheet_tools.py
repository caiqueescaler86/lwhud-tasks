"""Read-only spreadsheet tools. The model selects parameters, never invents rows."""
import csv
import io
import json
import math
import re
import sqlite3
import time
from collections import Counter

from core import METRICS, number
from sheet_chat import SheetChatError, sanitize_cell
from partition_args import normalize_partition_args
from team_chat import build_teams, render_teams, resolve_leaders

MAX_ROWS = 2000
MAX_RESULT_BYTES = 128 * 1024
NUMERIC_COLUMNS = frozenset(METRICS.values())


def tool(name, description, properties, required):
    return {'type': 'function', 'function': {'name': name, 'description': description,
            'parameters': {'type': 'object', 'properties': properties,
                           'required': required, 'additionalProperties': False}}}


def configure_tools(payload, fields, previous):
    fields = tuple(fields)
    payload['messages'][0]['content'] += (
        '\nUse exactly one tool per request. The portal displays its real result directly. '
        'For any division, allocation or balancing of rows, use partition_rows; do not '
        'generate the member list yourself. Choose metric, group count and leaders from '
        'the actual user request and spreadsheet metadata, with no preset names or metric. '
        'Every row is accessible to the calculation tools; metadata hints may be incomplete. '
        'groups is an integer; metric is the exact numeric metric key. '
        'leaders is a list of actual names, one per group if requested. '
        'Omit include_names (or use an empty list) to partition ALL rows; '
        'provide a nonempty selection ONLY when the user explicitly requests a subset. '
        'For other quantitative questions use query_table, including follow-ups. '
        'Only use explain for clarification or qualitative discussion without a calculation. '
        'Never invent rows or use guessed totals. SQLite players columns: '
        + json.dumps(fields, ensure_ascii=False) + '. Numeric fields are typed, missing values NULL. '
        'Quote column names with double quotes. previous_groups is the last computed '
        'assignment, with team (integer), leader (text), Jogador and numeric columns. '
        'Previous assignment available: ' + ('yes' if previous else 'no') + '.'
    )
    payload.update(temperature=0, tool_choice='required', parallel_tool_calls=False,
                   tools=[
        tool('partition_rows', 'Partition every selected spreadsheet row exactly once into near-equal size groups, balancing the sum of a chosen numeric metric. Optional leaders are actual player names or unique aliases, one per group. The application computes and verifies the assignment.',
             {'groups': {'type':'integer','minimum':2,'maximum':12},
              'metric': {'type':'string','enum':sorted(METRICS),
                         'description':'Numeric metric key matching the requested spreadsheet column.'},
              'leaders': {'type':'array','items':{'type':'string'},'maxItems':12,
                          'description':'Actual player names, one per group when requested; otherwise omit.'},
              'include_names': {'type':'array','items':{'type':'string'},'maxItems':MAX_ROWS,
                                'description':'Omit or empty for all players; nonempty only for an explicitly requested subset.'}},
             ['groups','metric']),
        tool('query_table', 'Run one read-only SQLite SELECT or WITH query over the current players table or the previous_groups snapshot. Use real columns and SQL aggregation, never guessed numeric literals. Return rows suitable for the requested result.',
             {'sql':{'type':'string','maxLength':4000}}, ['sql']),
        tool('explain', 'A short clarification or qualitative explanation only; do not claim any spreadsheet calculation or player assignment.',
             {'text':{'type':'string','maxLength':1200}}, ['text']),
    ])
    return payload


def partition(rows, args, language):
    count, metric, leaders, include = normalize_partition_args(args, METRICS, MAX_ROWS)
    if include is not None:
        wanted = set(include)
        rows = [r for r in rows if r.get('Jogador') in wanted]
        if {r.get('Jogador') for r in rows} != wanted:
            raise SheetChatError('PARTITION-UNKNOWN-PLAYER')
    names = [r.get('Jogador') for r in rows]
    if (len(names) < count or len(names) > MAX_ROWS or any(not n for n in names)
            or len(set(names)) != len(names)):
        raise SheetChatError('PARTITION-INVALID-OR-DUPLICATE-ROSTER')
    try:
        anchors = [names[i] for i in resolve_leaders(rows, leaders)]
        state = build_teams(rows, count, metric, leaders)
    except ValueError:
        raise SheetChatError('PARTITION-LEADER-OR-METRIC-UNAVAILABLE') from None
    groups = state['groups']
    assigned = [p['name'] for g in groups for p in g]
    sizes = [len(g) for g in groups]
    if (len(groups)!=count or Counter(assigned)!=Counter(names) or max(sizes)-min(sizes)>1
            or any(leader not in [p['name'] for p in groups[i]] for i,leader in enumerate(anchors))
            or state['leaders'] != (anchors or [None]*count)):
        raise SheetChatError('PARTITION-VALIDATION-FAILED')
    labels = {'pt':'Verificado', 'en':'Verified', 'zh':'已验证', 'tr':'Doğrulandı'}
    return render_teams(state, metric, language) + f'\n\n{labels.get(language,"Verified")}: {len(assigned)}/{len(names)} · duplicates: 0', state


def ident(name):
    return '"' + name.replace('"','""') + '"'


def typed(value, field):
    if field in NUMERIC_COLUMNS:
        n = number(value)
        if n is None or not math.isfinite(n):
            return None
        return int(n) if float(n).is_integer() and abs(n)<2**63 else n
    return sanitize_cell(value) or None


SAFE_FUNCTIONS = frozenset('abs avg coalesce count dense_rank first_value group_concat ifnull iif instr lag last_value lead length like lower ltrim max min nullif rank replace round row_number rtrim substr sum total trim typeof upper'.split())


def query_table(rows, fields, previous, sql):
    if (not isinstance(sql,str) or len(sql)>4000 or not re.match(r'\s*(select|with)\b',sql,re.I)
            or len(rows)>MAX_ROWS):
        raise SheetChatError('QUERY-INVALID')
    fields = tuple(fields)
    prev_fields = ('team','leader','Jogador') + tuple(f for f in fields if f in NUMERIC_COLUMNS)
    conn = sqlite3.connect(':memory:')
    try:
        for table, columns, records in (
            ('players',fields,([typed(r.get(f),f) for f in fields] for r in rows)),
            ('previous_groups',prev_fields,([i+1,previous['leaders'][i],p['name']]+[p['values'].get(k) for f in prev_fields[3:] for k in METRICS if METRICS[k]==f]
                for i,g in enumerate(previous['groups']) for p in g) if previous else []),
        ):
            conn.execute('CREATE TABLE '+table+' ('+','.join(ident(f)+(' REAL' if f in NUMERIC_COLUMNS else ' INTEGER' if f=='team' else ' TEXT') for f in columns)+')')
            conn.executemany('INSERT INTO '+table+' VALUES ('+','.join('?' for _ in columns)+')',records)
        conn.execute('PRAGMA query_only=ON')
        if hasattr(conn,'setlimit'):
            conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,MAX_RESULT_BYTES)
            conn.setlimit(sqlite3.SQLITE_LIMIT_COLUMN,100)
        accessed = set()
        def authorize(action,arg1,arg2,db,trigger):
            if action == sqlite3.SQLITE_SELECT:
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_READ and arg1 in ('players','previous_groups') and db in ('main',None):
                accessed.add(arg1)
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_FUNCTION and (arg2 or '').lower() in SAFE_FUNCTIONS:
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY
        conn.set_authorizer(authorize)
        deadline = time.monotonic()+0.75
        steps = [0]
        def progress():
            steps[0]+=1000
            return steps[0]>500000 or time.monotonic()>deadline
        conn.set_progress_handler(progress,1000)
        cur=conn.execute(sql)
        if not accessed or ('previous_groups' in accessed and not previous):
            raise SheetChatError('QUERY-SOURCE-UNAVAILABLE')
        result=cur.fetchmany(MAX_ROWS+1)
        if len(result)>MAX_ROWS:
            raise SheetChatError('QUERY-RESULT-TOO-LARGE')
        out=io.StringIO(newline='')
        writer=csv.writer(out,lineterminator='\n')
        writer.writerow([sanitize_cell(c[0]) for c in cur.description])
        for row in result:
            writer.writerow([sanitize_cell(v) for v in row])
        text=out.getvalue()
        if len(text.encode('utf-8'))>MAX_RESULT_BYTES:
            raise SheetChatError('QUERY-RESULT-TOO-LARGE')
        return text.rstrip('\n')
    except sqlite3.Error:
        raise SheetChatError('QUERY-REJECTED-OR-TOO-COMPLEX') from None
    finally:
        conn.close()


def execute_response(data, rows, fields, previous, language):
    choice = data['choices'][0]
    if choice.get('finish_reason')=='length':
        raise SheetChatError('MODEL-TOOL-TRUNCATED')
    calls=choice.get('message',{}).get('tool_calls') or []
    if len(calls)!=1:
        raise SheetChatError('MODEL-CALCULATION-NOT-EXECUTED')
    function=calls[0]['function']
    raw=function.get('arguments')
    if not isinstance(raw,str) or len(raw)>32768:
        raise SheetChatError('MODEL-INVALID-TOOL-ARGUMENTS')
    try:
        args=json.loads(raw)
    except (ValueError,TypeError):
        raise SheetChatError('MODEL-INVALID-TOOL-ARGUMENTS') from None
    if not isinstance(args,dict):
        raise SheetChatError('MODEL-INVALID-TOOL-ARGUMENTS')
    name=function.get('name')
    if name=='partition_rows':
        return partition(rows,args,language)
    if name=='query_table' and set(args)=={'sql'}:
        labels={'pt':'Resultado calculado (CSV)','en':'Calculated result (CSV)','zh':'计算结果 (CSV)','tr':'Hesaplanan sonuç (CSV)'}
        return labels.get(language,labels['en'])+'\n'+query_table(rows,fields,previous,args['sql']),previous
    if name=='explain' and set(args)=={'text'} and isinstance(args['text'],str) and 0<len(args['text'])<=1200:
        labels={'pt':'Sem cálculo executado','en':'No calculation executed','zh':'未执行计算','tr':'Hesaplama yapılmadı'}
        return labels.get(language,labels['en'])+'\n'+sanitize_cell(args['text']),previous
    raise SheetChatError('MODEL-INVALID-TOOL-ARGUMENTS')
