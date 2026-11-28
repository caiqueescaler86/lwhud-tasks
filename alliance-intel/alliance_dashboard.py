"""Alliance Intel web dashboard backed by one already-fetched, UID-free NWG snapshot.

All aggregations are local. No HTTP, SQL, Groq, or database reads are performed here.
Rankings represent observed profiles, never official game rankings.
"""
from __future__ import annotations

import csv
import io
from collections import defaultdict


NAME = 'Jogador'
ROLE = 'Cargo'
CAREER = 'Profiss\u00e3o (c\u00f3digo)'
LEVEL = 'N\u00edvel profiss\u00e3o'
POWER = 'Total Power'
KILLS = 'Kills'
HERO = 'Hero Total Power'
TROOPS = 'Poder tropa'
HQ = 'HQ'
ARENA = 'Score Arena'
TAG = 'Tag'
SERVER = 'Servidor'
STATUS = 'Status'
OBSERVED = '\u00daltima obs.'
METRICS = (POWER, KILLS, HERO, TROOPS, LEVEL, HQ, ARENA)
MEMBER_COLUMNS = (NAME, ROLE, CAREER, LEVEL, POWER, KILLS, HQ, HERO, TROOPS, STATUS, OBSERVED)


LABELS = {
    'pt': {
        'overview': 'Vis\u00e3o geral', 'members': 'Membros', 'rankings': 'Rankings',
        'compare': 'Compara\u00e7\u00f5es', 'ai': 'IA', 'players': 'Jogadores observados',
        'power': 'Poder somado (observado)', 'kills': 'Abates somados (observados)',
        'power_covered': 'Perfis com poder', 'roles': 'Distribui\u00e7\u00e3o por cargo',
        'careers': 'Profiss\u00f5es', 'search': 'Buscar jogador', 'all': 'Todos',
        'filter_role': 'Cargo', 'filter_career': 'Profiss\u00e3o', 'ranking_metric': 'M\u00e9trica',
        'ranking_info': 'Posi\u00e7\u00f5es calculadas entre os perfis vis\u00edveis; n\u00e3o s\u00e3o rankings oficiais do jogo.',
        'ranking_none': 'N\u00e3o h\u00e1 valores registrados para essa m\u00e9trica.',
        'coverage': '{known} de {total} jogadores t\u00eam essa m\u00e9trica.',
        'comparison_warning': 'Comparar alian\u00e7as diferentes requer uma fonte autorizada de outras alian\u00e7as. Os dados atuais cobrem somente a NWG.',
        'compare_dimension': 'Comparar grupos da NWG por', 'left': 'Grupo A', 'right': 'Grupo B',
        'group_role': 'Cargo', 'group_career': 'Profiss\u00e3o',
        'group_missing': 'N\u00e3o informado', 'members_count': 'Membros',
        'average_power': 'Poder m\u00e9dio observado', 'sum_power': 'Poder somado observado',
        'empty_compare': 'S\u00e3o necess\u00e1rios dois grupos diferentes para comparar.',
        'capture_warning': 'Dados baseados em perfis hist\u00f3ricos: podem incluir ex-membros e valores antigos.',
        'snapshot_warning': 'Estat\u00edsticas do snapshot, n\u00e3o o poder ou o total oficial da alian\u00e7a.',
        'csv': 'Exportar membros (sem UID)', 'rank': 'Posi\u00e7\u00e3o local',
        'no_rows': 'Nenhum jogador corresponde aos filtros.', 'visible': '{visible} de {total} jogadores',
    },
    'en': {
        'overview': 'Overview', 'members': 'Members', 'rankings': 'Rankings',
        'compare': 'Comparisons', 'ai': 'AI', 'players': 'Observed players',
        'power': 'Observed combined power', 'kills': 'Observed combined kills',
        'power_covered': 'Profiles with power', 'roles': 'Players by alliance rank',
        'careers': 'Professions', 'search': 'Search player', 'all': 'All',
        'filter_role': 'Rank', 'filter_career': 'Profession', 'ranking_metric': 'Metric',
        'ranking_info': 'Positions calculated among visible profiles; not official game rankings.',
        'ranking_none': 'No recorded values for this metric.',
        'coverage': '{known} of {total} players have this metric.',
        'comparison_warning': 'Comparing different alliances requires access to authorized rival alliance data. The current reader only exposes NWG.',
        'compare_dimension': 'Compare NWG groups by', 'left': 'Group A', 'right': 'Group B',
        'group_role': 'Rank', 'group_career': 'Profession', 'group_missing': 'Not recorded',
        'members_count': 'Players', 'average_power': 'Observed average power',
        'sum_power': 'Observed combined power', 'empty_compare': 'Two distinct groups are required.',
        'capture_warning': 'Based on historical player profiles: may include former members or stale values.',
        'snapshot_warning': 'Snapshot totals, not official alliance size or alliance power.',
        'csv': 'Export members (without UID)', 'rank': 'Local position',
        'no_rows': 'No players match these filters.', 'visible': '{visible} of {total} players',
    },
    'zh': {
        'overview': '\u6982\u89c8', 'members': '\u6210\u5458', 'rankings': '\u6392\u540d',
        'compare': '\u5bf9\u6bd4', 'ai': 'AI', 'players': '\u5df2\u89c2\u5bdf\u73a9\u5bb6',
        'power': '\u5df2\u89c2\u5bdf\u603b\u6218\u529b', 'kills': '\u5df2\u89c2\u5bdf\u603b\u51fb\u6740',
        'power_covered': '\u6709\u6218\u529b\u6570\u636e\u7684\u73a9\u5bb6',
        'roles': '\u6309\u804c\u4f4d\u5206\u5e03', 'careers': '\u804c\u4e1a',
        'search': '\u641c\u7d22\u73a9\u5bb6', 'all': '\u5168\u90e8',
        'filter_role': '\u804c\u4f4d', 'filter_career': '\u804c\u4e1a',
        'ranking_metric': '\u6307\u6807',
        'ranking_info': '\u4ec5\u6309\u5df2\u89c2\u5bdf\u6570\u636e\u8ba1\u7b97\u6392\u540d\uff0c\u4e0d\u662f\u6e38\u620f\u5b98\u65b9\u6392\u540d\u3002',
        'ranking_none': '\u8be5\u6307\u6807\u6ca1\u6709\u6570\u636e\u3002',
        'coverage': '{known}/{total} \u540d\u73a9\u5bb6\u6709\u8be5\u6307\u6807\u3002',
        'comparison_warning': '\u5bf9\u6bd4\u5176\u4ed6\u8054\u76df\u9700\u8981\u6388\u6743\u6570\u636e\uff1b\u76ee\u524d\u4ec5\u6709 NWG \u6570\u636e\u3002',
        'compare_dimension': '\u6309\u5206\u7ec4\u5bf9\u6bd4', 'left': '\u7ec4 A', 'right': '\u7ec4 B',
        'group_role': '\u804c\u4f4d', 'group_career': '\u804c\u4e1a',
        'group_missing': '\u672a\u8bb0\u5f55', 'members_count': '\u73a9\u5bb6',
        'average_power': '\u5e73\u5747\u6218\u529b', 'sum_power': '\u603b\u6218\u529b',
        'empty_compare': '\u9700\u8981\u4e24\u4e2a\u4e0d\u540c\u7684\u7ec4\u3002',
        'capture_warning': '\u5386\u53f2\u8d44\u6599\u53ef\u80fd\u5305\u542b\u5df2\u9000\u76df\u6210\u5458\u3002',
        'snapshot_warning': '\u6b64\u4e3a\u89c2\u5bdf\u6570\u636e\uff0c\u975e\u5b98\u65b9\u8054\u76df\u603b\u503c\u3002',
        'csv': '\u5bfc\u51fa\u6210\u5458\uff08\u4e0d\u542b UID\uff09', 'rank': '\u672c\u5730\u6392\u540d',
        'no_rows': '\u6ca1\u6709\u5339\u914d\u7684\u73a9\u5bb6\u3002', 'visible': '{visible}/{total} \u540d\u73a9\u5bb6',
    },
    'tr': {
        'overview': 'Genel bak\u0131\u015f', 'members': '\u00dcyeler', 'rankings': 'S\u0131ralamalar',
        'compare': 'Kar\u015f\u0131la\u015ft\u0131rmalar', 'ai': 'YZ', 'players': 'G\u00f6zlenen oyuncular',
        'power': 'G\u00f6zlenen toplam g\u00fc\u00e7', 'kills': 'G\u00f6zlenen toplam \u00f6ld\u00fcrme',
        'power_covered': 'G\u00fcc\u00fc bilinen oyuncular', 'roles': 'R\u00fctbe da\u011f\u0131l\u0131m\u0131',
        'careers': 'Meslekler', 'search': 'Oyuncu ara', 'all': 'T\u00fcm\u00fc',
        'filter_role': 'R\u00fctbe', 'filter_career': 'Meslek', 'ranking_metric': 'Metrik',
        'ranking_info': 'S\u0131ralamalar g\u00f6zlenen profiller aras\u0131nda hesaplan\u0131r; oyunun resm\u00ee s\u0131ralamas\u0131 de\u011fildir.',
        'ranking_none': 'Bu metrik i\u00e7in veri yok.',
        'coverage': '{known}/{total} oyuncu i\u00e7in veri mevcut.',
        'comparison_warning': 'Di\u011fer ittifaklarla kar\u015f\u0131la\u015ft\u0131rma i\u00e7in yetkili veri gerekir. \u015eu anda yaln\u0131zca NWG mevcut.',
        'compare_dimension': 'NWG gruplar\u0131n\u0131 kar\u015f\u0131la\u015ft\u0131r',
        'left': 'Grup A', 'right': 'Grup B', 'group_role': 'R\u00fctbe',
        'group_career': 'Meslek', 'group_missing': 'Kaydedilmedi',
        'members_count': 'Oyuncular', 'average_power': 'Ortalama g\u00fc\u00e7',
        'sum_power': 'Toplam g\u00fc\u00e7', 'empty_compare': '\u0130ki farkl\u0131 grup gerekli.',
        'capture_warning': 'Ge\u00e7mi\u015f profiller eski \u00fcyeleri i\u00e7erebilir.',
        'snapshot_warning': 'Bunlar g\u00f6zlenen de\u011ferlerdir, resm\u00ee ittifak toplamlar\u0131 de\u011fil.',
        'csv': '\u00dcyeleri d\u0131\u015fa aktar (UID yok)', 'rank': 'Yerel s\u0131ra',
        'no_rows': 'Filtreyle e\u015fle\u015fen oyuncu yok.', 'visible': '{visible}/{total} oyuncu',
    },
}


def label(language, key, **kwargs):
    value = LABELS.get(language, LABELS['en']).get(key, LABELS['en'][key])
    return value.format(**kwargs)


def numeric(value):
    """Return None for missing data rather than treating missing as zero."""
    if value is None or value == '' or isinstance(value, bool):
        return None
    try:
        result = int(str(value).strip())
    except (ValueError, TypeError):
        return None
    return result if result >= 0 else None


def summary(rows):
    powers = [v for r in rows if (v := numeric(r.get(POWER))) is not None]
    kills = [v for r in rows if (v := numeric(r.get(KILLS))) is not None]
    return {'players': len(rows), 'power': sum(powers), 'power_known': len(powers),
            'kills': sum(kills), 'kills_known': len(kills)}


def grouped(rows, field):
    bins = defaultdict(list)
    for r in rows:
        bins[str(r.get(field) or '').strip() or '—'].append(r)
    result = []
    for name, players in bins.items():
        info = summary(players)
        result.append({'group': name, 'players': info['players'],
                       'power': info['power'], 'power_known': info['power_known'],
                       'average_power': round(info['power'] / info['power_known'])
                       if info['power_known'] else None})
    return sorted(result, key=lambda x: (-x['players'], x['group']))


def rankings(rows, metric, limit=100):
    if metric not in METRICS:
        raise ValueError('Unsupported metric')
    values = [(r, numeric(r.get(metric))) for r in rows]
    known = [(r, value) for r, value in values if value is not None]
    known.sort(key=lambda entry: (-entry[1], str(entry[0].get(NAME, '')).casefold()))
    return [{'position': index, 'player': r.get(NAME, ''), 'role': r.get(ROLE, ''),
             'career': r.get(CAREER, ''), 'value': value}
            for index, (r, value) in enumerate(known[:limit], start=1)], len(known)


def members_csv(rows):
    """No UID export; prefix formula-like cells to prevent spreadsheet formula injection."""
    output = io.StringIO(newline='')
    writer = csv.DictWriter(output, fieldnames=MEMBER_COLUMNS, delimiter=';', extrasaction='ignore')
    writer.writeheader()
    for row in rows:
        safe = {}
        for col in MEMBER_COLUMNS:
            value = str(row.get(col) or '').replace('\x00', '').replace('\r', ' ').replace('\n', ' ')
            if value.lstrip().startswith(('=', '+', '-', '@')):
                value = "'" + value
            safe[col] = value
        writer.writerow(safe)
    return ('\ufeff' + output.getvalue()).encode('utf-8')


def show_overview(st, rows, language, source):
    from core import career_label
    info = summary(rows)
    st.caption(label(language, 'snapshot_warning'))
    a, b, c, d = st.columns(4)
    a.metric(label(language, 'players'), info['players'])
    b.metric(label(language, 'power'), f"{info['power']:,}")
    c.metric(label(language, 'kills'), f"{info['kills']:,}")
    d.metric(label(language, 'power_covered'), f"{info['power_known']}/{info['players']}")
    left, right = st.columns(2)
    with left:
        st.subheader(label(language, 'roles'))
        items = grouped(rows, ROLE)
        st.bar_chart([{'role': x['group'], 'players': x['players']} for x in items],
                     x='role', y='players')
    with right:
        st.subheader(label(language, 'careers'))
        items = grouped(rows, CAREER)
        st.bar_chart([{'profession': career_label(x['group'], language)
                       if x['group'] != '—' else label(language, 'group_missing'),
                       'players': x['players']} for x in items],
                     x='profession', y='players')


def show_members(st, rows, language):
    from core import career_label, norm
    a, b, c = st.columns([3, 1, 1])
    search = a.text_input(label(language, 'search'), key='dashboard_member_search')
    roles = sorted({str(r.get(ROLE, '')) for r in rows if r.get(ROLE)})
    careers = sorted({str(r.get(CAREER, '')) for r in rows if r.get(CAREER)})
    selected_role = b.selectbox(label(language, 'filter_role'), [''] + roles,
                                key='dashboard_role', format_func=lambda x: x or label(language, 'all'))
    selected_career = c.selectbox(label(language, 'filter_career'), [''] + careers,
                                  key='dashboard_career',
                                  format_func=lambda x: career_label(x, language) if x else label(language, 'all'))
    selected = [r for r in rows if (not search or norm(search) in norm(r.get(NAME, '')))
                and (not selected_role or r.get(ROLE) == selected_role)
                and (not selected_career or r.get(CAREER) == selected_career)]
    st.caption(label(language, 'visible', visible=len(selected), total=len(rows)))
    if not selected:
        st.info(label(language, 'no_rows'))
        return
    display = []
    for r in selected:
        item = {key: r.get(key, '') for key in MEMBER_COLUMNS}
        item[CAREER] = career_label(item[CAREER], language)
        for key in (LEVEL, POWER, KILLS, HQ, HERO, TROOPS):
            item[key] = numeric(item[key])
        display.append(item)
    from i18n import field_title
    number_cols = (LEVEL, POWER, KILLS, HQ, HERO, TROOPS)
    config = {key: (st.column_config.NumberColumn(field_title(language, key), format='%d')
                    if key in number_cols else st.column_config.TextColumn(field_title(language, key)))
              for key in MEMBER_COLUMNS}
    st.dataframe(display, column_config=config, hide_index=True, use_container_width=True, height=500)
    st.download_button(label(language, 'csv'), data=members_csv(selected),
                       file_name='NWG_members_without_UID.csv', mime='text/csv',
                       key='dashboard_members_download')


def show_rankings(st, rows, language):
    from i18n import field_title
    from core import career_label
    st.info(label(language, 'ranking_info'))
    metric = st.selectbox(label(language, 'ranking_metric'), METRICS,
                          key='dashboard_rank_metric',
                          format_func=lambda m: field_title(language, m))
    items, known = rankings(rows, metric, limit=200)
    st.caption(label(language, 'coverage', known=known, total=len(rows)))
    if not items:
        st.info(label(language, 'ranking_none'))
        return
    st.dataframe([{label(language, 'rank'): r['position'],
                   NAME: r['player'], ROLE: r['role'],
                   CAREER: career_label(r['career'], language),
                   field_title(language, metric): r['value']} for r in items],
                 hide_index=True, use_container_width=True, height=510)


def show_comparison(st, rows, language):
    from core import career_label
    st.info(label(language, 'comparison_warning'))
    dimension = st.radio(label(language, 'compare_dimension'), [ROLE, CAREER],
                         horizontal=True, key='dashboard_group_dimension',
                         format_func=lambda x: label(language, 'group_role' if x == ROLE else 'group_career'))
    groups = grouped(rows, dimension)
    if len(groups) < 2:
        st.info(label(language, 'empty_compare'))
        return
    names = [g['group'] for g in groups]
    form = lambda x: career_label(x, language) if dimension == CAREER and x != '—' else x
    left, right = st.columns(2)
    first = left.selectbox(label(language, 'left'), names, index=0, key='dashboard_left_' + dimension, format_func=form)
    second = right.selectbox(label(language, 'right'), names, index=1, key='dashboard_right_' + dimension, format_func=form)
    if first == second:
        st.info(label(language, 'empty_compare'))
        return
    selection = [next(g for g in groups if g['group'] == name) for name in (first, second)]
    st.dataframe([{label(language, 'compare_dimension'): form(g['group']),
                   label(language, 'members_count'): g['players'],
                   label(language, 'sum_power'): g['power'] if g['power_known'] else None,
                   label(language, 'average_power'): g['average_power'],
                   label(language, 'power_covered'): f"{g['power_known']}/{g['players']}"}
                  for g in selection], hide_index=True, use_container_width=True)
    st.caption(label(language, 'snapshot_warning'))
