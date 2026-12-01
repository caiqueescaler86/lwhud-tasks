"""Deterministic team assignment and session-local follow-up analysis."""
from __future__ import annotations

import re
import unicodedata
from core import METRICS, format_value, norm, number
from i18n import field_title

WORDS = r'(?:grupos?|equipes?|times?|teams?|squads?|groups?|takımlar?|takimlar?|takim|ekip(?:ler)?|队伍|战队|小队|队)'
CREATE = r'\b(?:divid\w*|divis\w*|separ\w*|distribu\w*|agrup\w*|mont\w*|form\w*|cri\w*|organiz\w*|balanc\w*|split|divide|make|create|assign|build|form|balance|group|olustur\w*|bol\w*|ayir\w*)\b|分成|分组|组队|组成|平衡'
AVG = r'\b(?:media|medio|medias|medios|average|mean|ortalama)\b|平均'
SUM = r'\b(?:total|totais|sum|soma|toplam)\b|总计|总和|总数|总'
LEADER = r'\b(?:lider(?:es)?|leaders?|capit(?:ao|aes)|captains?)\b|队长|liderler'
COUNT_WORDS = {'dois':2,'duas':2,'tres':3,'quatro':4,'cinco':5,'seis':6,'sete':7,'oito':8,'nove':9,'dez':10,'onze':11,'doze':12,'two':2,'three':3,'four':4,'five':5,'six':6,'seven':7,'eight':8,'nine':9,'ten':10,'eleven':11,'twelve':12}

LABELS = {
    'pt': ('Equipe', 'Líder', 'jogadores', 'Total', 'Média', 'com dados', 'Sem dados', 'Equipes equilibradas por', 'aproximação; não é garantia de resultado ótimo', 'Mesma divisão anterior e mesmos dados.', 'Nenhuma divisão salva nesta sessão. Crie os times primeiro.', 'Informe entre 2 e 12 equipes.', 'Informe exatamente um líder por equipe, separado por vírgulas.', 'Líder ausente ou ambíguo', 'Jogadores insuficientes para essa divisão.', 'Não há dados válidos da métrica para equilibrar os times.'),
    'en': ('Team', 'Leader', 'players', 'Total', 'Average', 'with data', 'Missing data', 'Teams balanced by', 'approximate; not guaranteed optimal', 'Same previous assignment and data.', 'No saved teams in this session. Create teams first.', 'Specify between 2 and 12 teams.', 'Specify exactly one leader per team, separated by commas.', 'Missing or ambiguous leader', 'Not enough players for this assignment.', 'No valid metric data to balance teams.'),
    'zh': ('队伍', '队长', '玩家', '总计', '平均', '有数据', '缺少数据', '按此指标平衡队伍：', '近似方案，不能保证最优', '沿用上次分队及数据。', '本次会话没有保存的队伍，请先分队。', '请指定 2 至 12 支队伍。', '每队指定一名队长，以逗号分隔。', '队长不存在或有歧义', '玩家数量不足。', '没有有效的指标数据。'),
    'tr': ('Takım', 'Lider', 'oyuncu', 'Toplam', 'Ortalama', 'verisi var', 'Veri eksik', 'Dengeleme ölçütü', 'yaklaşık; optimum garanti edilmez', 'Önceki takımlar ve aynı veriler.', 'Bu oturumda kayıtlı takım yok. Önce takımları oluşturun.', '2 ile 12 arasında takım belirtin.', 'Her takım için virgülle ayrılmış bir lider belirtin.', 'Lider bulunamadı veya belirsiz', 'Yeterli oyuncu yok.', 'Dengeleme için geçerli ölçüm verisi yok.'),
}


def plain(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', value.lower()) if not unicodedata.combining(c))


def has_team_word(question):
    return bool(re.search(WORDS, plain(question)))


def requested_count(question):
    q = plain(question)
    digits = re.search(r'(?<!\d)(\d{1,2})\s*' + WORDS + r'|' + WORDS + r'\s*(\d{1,2})(?!\d)', q)
    if digits:
        return int(digits.group(1) or digits.group(2))
    words = '|'.join(COUNT_WORDS)
    found = re.search(r'\b(' + words + r')\s+' + WORDS, q)
    return COUNT_WORDS[found.group(1)] if found else None


def is_creation(question):
    q = plain(question)
    return has_team_word(question) and bool(re.search(CREATE, q))


def chosen_metric(question, default='total_power'):
    q = norm(question)
    for metric, words in [('kills', ('kill','abate','击杀','击败','oldur')),
                          ('hero_power', ('heroi','hero','英雄','kahraman')),
                          ('troop_power', ('tropa','troop','部队','birlik')),
                          ('total_power', ('poder','power','战力','guc'))]:
        if any(w in q for w in words):
            return metric
    return default


def leader_names(question):
    """Extract explicit lists, preserving actual spellings and punctuation in names."""
    pattern = r'(?:^|[.!?;\n])\s*([^.!?;\n]+?)\s+(?:s[aã]o|ser[aã]o|are|will be)\s+(?:(?:os|as|the)\s+)?(?:l[ií]deres|leaders|capit[aã]es|captains)\b'
    match = re.search(pattern, question, re.I)
    if not match:
        match = re.search(r'(?:l[ií]deres|leaders|capit[aã]es|captains|队长|liderler)\s*(?:[:=]|\bs[aã]o\b|\bare\b)\s*([^.!?;\n]+)', question, re.I)
    if not match:
        return []
    return [s.strip(' \t"\'') for s in re.split(r',|，|、|\s+(?:e|and|ve)\s+', match.group(1), flags=re.I) if s.strip()]


def name_key(name):
    # Explicit, conservative visual aliases for stylized player names.
    return norm(name).translate(str.maketrans({'ξ':'e', 'ω':'o'}))


def resolve_leaders(rows, names):
    found = []
    for name in names:
        key = name_key(name)
        exact = [i for i,r in enumerate(rows) if key and name_key(r['Jogador']) == key]
        matches = exact or [i for i,r in enumerate(rows) if key and name_key(r['Jogador']).startswith(key)]
        if len(matches) != 1 or matches[0] in found:
            raise ValueError(name)
        found.append(matches[0])
    return found


def metric_value(row, metric):
    v = number(row.get(METRICS[metric]))
    return v if v is not None and v >= 0 else None


def build_teams(rows, count, metric, leaders=()):
    """Equal-size groups, fixed leaders, greedy assignment + bounded pair swaps."""
    if metric not in METRICS:
        raise ValueError('metric')
    if not 2 <= count <= 12 or len(rows) < count:
        raise ValueError('size')
    if leaders and len(leaders) != count:
        raise ValueError('leaders')
    leader_ids = resolve_leaders(rows, leaders)
    entries = [{'name':r['Jogador'], 'values':{k:metric_value(r,k) for k in METRICS}} for r in rows]
    values = [e['values'][metric] for e in entries]
    if all(v is None for v in values):
        raise ValueError('missing')
    base, extra = divmod(len(rows), count)
    caps = [base + (i < extra) for i in range(count)]
    groups = [[] for _ in caps]
    sums = [0.0]*count
    known = [0]*count
    for i, idx in enumerate(leader_ids):
        groups[i].append(idx)
        if values[idx] is not None:
            sums[i] += values[idx]
            known[i] += 1
    remaining = sorted((i for i in range(len(rows)) if i not in leader_ids),
                       key=lambda i:(values[i] is None, -(values[i] or 0), entries[i]['name'].casefold(), i))
    for idx in remaining:
        eligible = [i for i in range(count) if len(groups[i]) < caps[i]]
        if values[idx] is None:
            dst = min(eligible, key=lambda i:(len(groups[i])-known[i],len(groups[i]),sums[i],i))
        else:
            dst = min(eligible, key=lambda i:(sums[i],len(groups[i]),i))
            sums[dst] += values[idx]
            known[dst] += 1
        groups[dst].append(idx)
    # Never move a named leader; compare only known-for-known swaps.
    # Strictly improve the spread of known totals; keep work bounded.
    locked = set(leader_ids)
    if len(rows) <= 200:
        for _ in range(12):
            best = None
            spread = max(sums)-min(sums)
            for a in range(count):
                for b in range(a+1,count):
                    for ia in groups[a]:
                        if ia in locked or values[ia] is None:
                            continue
                        for ib in groups[b]:
                            if ib in locked or values[ib] is None:
                                continue
                            delta = values[ib]-values[ia]
                            proposed = sums.copy()
                            proposed[a] += delta
                            proposed[b] -= delta
                            score = max(proposed)-min(proposed)
                            if score + 1e-6 < spread:
                                spread, best = score, (a,b,ia,ib,proposed)
            if best is None:
                break
            a,b,ia,ib,sums = best
            groups[a][groups[a].index(ia)] = ib
            groups[b][groups[b].index(ib)] = ia
    return {'metric':metric, 'groups':[[entries[idx] for idx in group] for group in groups],
            'leaders':[entries[i]['name'] for i in leader_ids] or [None]*count}


def render_teams(state, metric, language='pt', include_players=True):
    l = LABELS.get(language,LABELS['en'])
    title = field_title(language, METRICS[metric])
    lines = [f'{l[7]} {title} ({l[8]}).' if include_players else l[9]]
    for i, group in enumerate(state['groups']):
        values = [p['values'].get(metric) for p in group]
        measured = [v for v in values if v is not None]
        total = sum(measured) if measured else None
        average = total/len(measured) if measured else None
        leader = state['leaders'][i]
        header = f'{l[0]} {i+1}' + (f' · {l[1]}: {leader}' if leader else '')
        lines.extend(['', f'{header} · {len(group)} {l[2]}',
                      f'{l[3]} {title}: {format_value(total,metric,language)} · '
                      f'{l[4]} {title}: {format_value(average,metric,language)} · '
                      f'{len(measured)}/{len(group)} {l[5]}'])
        if include_players:
            lines.extend('• '+p['name']+' — '+(format_value(v,metric,language) if v is not None else l[6])
                         for p,v in zip(group,values))
    return '\n'.join(lines)


def handle_team_question(rows, question, state=None, language='pt'):
    """Return (answer, state) for team operations; None delegates other queries."""
    l = LABELS.get(language,LABELS['en'])
    q = plain(question)
    if not has_team_word(question):
        return None
    create = is_creation(question)
    stats = bool(re.search(AVG,q) or re.search(SUM,q) or re.search(r'\b(?:cada|each|por|per)\b',q))
    if not create and stats:
        if state is None:
            return l[10], None
        return render_teams(state,chosen_metric(question,state['metric']),language,False), state
    if not create:
        return None
    names = leader_names(question)
    count = requested_count(question) or (len(names) if names else None)
    if not count or not 2 <= count <= 12:
        return l[11], state
    if (re.search(LEADER,q) or names) and len(names) != count:
        return l[12], state
    if len(rows) < count:
        return l[14], state
    metric = chosen_metric(question)
    try:
        new_state = build_teams(rows,count,metric,names)
    except ValueError as exc:
        if str(exc) == 'missing':
            return l[15], state
        return l[13]+': '+str(exc), state
    return render_teams(new_state,metric,language), new_state
