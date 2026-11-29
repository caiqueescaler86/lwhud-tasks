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
        'rival_comparison': "Comparação entre todas as alianças capturadas",
        'activate_comparison': "A comparação entre alianças ainda precisa da atualização do SQL no Supabase. Reexecute alliance_reader_setup.sql; a NWG e o restante do site continuam funcionando.",
        'no_recent_alliances': "Menos de duas alianças disponíveis no banco. Abra os rankings de alianças com o HUD ativo.",
        'rival_data_warning': "Dados capturados e ainda retidos; não são valores em tempo real. Totais de membros observados podem ser parciais.",
        'alliance_power': "Poder da aliança",
        'alliance_kills': "Abates da aliança",
        'alliance_member_count': "Membros informados",
        'alliance_rank_power': "Rank oficial por poder",
        'comparison_observed': "Últimas capturas — {left} (A) / {right} (B) · UTC",
        'comparison_metric': "Métrica",
        'comparison_advantage': "Vantagem",
        'comparison_chart_metric': "Comparar visualmente",
        'comparison_missing_metrics': "Não há nenhuma métrica numérica disponível para as duas alianças.",
        'internal_comparison': "Comparar cargos e profissões da NWG (análise interna)",
        'tie': "Empate",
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

        'catalog_count': "Alianças capturadas: {count} · servidores: {servers}",
        'captured_power': "Poder dos membros vistos",
        'top10_power': "Top 10 poder",
        'top20_power': "Top 20 poder",
        'avg_power': "Poder médio observado",
        'top10_kills': "Kills Top 10",
        'top10_heroes': "Heróis Top 10",
        'avg_sovereign_phase': "Fase Soberano média",
        'captured_count': "Membros observados",
        'coverage_percent': "Cobertura (%)",
        'power_count': "Perfis com poder",
        'server_label': "Servidor",
        'alliance_left': "Aliança A",
        'alliance_right': "Aliança B",
        'catalog_search': "Busca por servidor, tag ou nome",
    },
    'en': {
        'rival_comparison': "Compare all captured alliances",
        'activate_comparison': "Cross-alliance comparison requires the updated Supabase SQL. Re-run alliance_reader_setup.sql; the NWG panels remain available.",
        'no_recent_alliances': "Fewer than two captured alliances remain in the database. Open alliance rankings with the HUD running.",
        'rival_data_warning': "Retained observations, not live values. Observed member totals may be partial.",
        'alliance_power': "Alliance power",
        'alliance_kills': "Alliance kills",
        'alliance_member_count': "Reported members",
        'alliance_rank_power': "Official power rank",
        'comparison_observed': "Last observations — {left} (A) / {right} (B) · UTC",
        'comparison_metric': "Metric",
        'comparison_advantage': "Higher-ranked side",
        'comparison_chart_metric': "Visual comparison",
        'comparison_missing_metrics': "No numeric metric available for both alliances.",
        'internal_comparison': "Compare NWG ranks and professions (internal)",
        'tie': "Tie",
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

        'catalog_count': "Captured alliances: {count} · servers: {servers}",
        'captured_power': "Observed member power",
        'top10_power': "Top 10 power",
        'top20_power': "Top 20 power",
        'avg_power': "Observed average power",
        'top10_kills': "Top 10 kills",
        'top10_heroes': "Top 10 hero power",
        'avg_sovereign_phase': "Average Sovereign phase",
        'captured_count': "Observed members",
        'coverage_percent': "Coverage (%)",
        'power_count': "Profiles with power",
        'server_label': "Server",
        'alliance_left': "Alliance A",
        'alliance_right': "Alliance B",
        'catalog_search': "Search server, tag or name",
    },
    'zh': {
        'rival_comparison': "所有已采集联盟对比",
        'activate_comparison': "需要在 Supabase 重新执行 alliance_reader_setup.sql 才能启用跨联盟对比。NWG 数据仍可用。",
        'no_recent_alliances': "数据库中可用的联盟少于两个。请运行 HUD 并打开联盟排行榜。",
        'rival_data_warning': "仅比较仍保留的采集数据，并非实时数据。成员统计可能不完整。",
        'alliance_power': "联盟战力",
        'alliance_kills': "联盟击杀",
        'alliance_member_count': "记录成员数",
        'alliance_rank_power': "官方战力排名",
        'comparison_observed': "最近记录 — {left} (A) / {right} (B) · UTC",
        'comparison_metric': "指标",
        'comparison_advantage': "领先联盟",
        'comparison_chart_metric': "图表比较",
        'comparison_missing_metrics': "没有双方都具备的数值指标。",
        'internal_comparison': "NWG 内部职级和职业对比",
        'tie': "持平",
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

        'catalog_count': "已采集联盟：{count} · 服务器：{servers}",
        'captured_power': "已观察成员战力",
        'top10_power': "前十战力",
        'top20_power': "前二十战力",
        'avg_power': "平均战力",
        'top10_kills': "前十击杀",
        'top10_heroes': "前十英雄战力",
        'avg_sovereign_phase': "平均主权阶段",
        'captured_count': "已观察成员",
        'coverage_percent': "覆盖率 (%)",
        'power_count': "有战力数据的成员",
        'server_label': "服务器",
        'alliance_left': "联盟 A",
        'alliance_right': "联盟 B",
        'catalog_search': "搜索服务器、标签或名称",
    },
    'tr': {
        'rival_comparison': "Kaydedilen tüm ittifakları karşılaştır",
        'activate_comparison': "İttifaklar arası karşılaştırma için Supabase üzerinde alliance_reader_setup.sql dosyasını yeniden çalıştırın. NWG verileri çalışmaya devam eder.",
        'no_recent_alliances': "Veritabanında ikiden az ittifak var. HUD açıkken sıralamaları açın.",
        'rival_data_warning': "Saklanan gözlemlerdir, canlı veri değildir. Üye toplamları eksik olabilir.",
        'alliance_power': "İttifak gücü",
        'alliance_kills': "İttifak öldürmeleri",
        'alliance_member_count': "Kayıtlı üyeler",
        'alliance_rank_power': "Resmi güç sıralaması",
        'comparison_observed': "Son kayıtlar — {left} (A) / {right} (B) · UTC",
        'comparison_metric': "Metrik",
        'comparison_advantage': "Önde olan",
        'comparison_chart_metric': "Grafik karşılaştırması",
        'comparison_missing_metrics': "Her iki ittifak için ortak sayısal ölçüm yok.",
        'internal_comparison': "NWG rütbe ve meslek karşılaştırması (dahili)",
        'tie': "Berabere",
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

        'catalog_count': "Kaydedilen ittifaklar: {count} · sunucular: {servers}",
        'captured_power': "Gözlenen üye gücü",
        'top10_power': "İlk 10 güç",
        'top20_power': "İlk 20 güç",
        'avg_power': "Ortalama gözlenen güç",
        'top10_kills': "İlk 10 öldürme",
        'top10_heroes': "İlk 10 kahraman gücü",
        'avg_sovereign_phase': "Ortalama egemen aşaması",
        'captured_count': "Gözlenen üyeler",
        'coverage_percent': "Kapsama (%)",
        'power_count': "Gücü bilinen profiller",
        'server_label': "Sunucu",
        'alliance_left': "İttifak A",
        'alliance_right': "İttifak B",
        'catalog_search': "Sunucu, etiket veya ad ara",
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



def alliance_title(alliance):
    tag = str(alliance.get('tag') or '').strip()
    name = str(alliance.get('name') or '').strip()
    title = f"{tag} | {name}" if tag and name and tag.casefold()!=name.casefold() else tag or name or '—'
    server=alliance.get('server')
    return f"#{server} · {title}" if server is not None else title


def comparison_metrics(left, right, language):
    """Compare observed facts; never treat unknown as zero."""
    spec=[('power','alliance_power'),('kills','alliance_kills'),
          ('member_count','alliance_member_count'),('rank_power','alliance_rank_power')]
    extra=(('captured_power','captured_power'),('top10_power','top10_power'),
           ('top20_power','top20_power'),('avg_power','avg_power'),
           ('top10_kills','top10_kills'),('top10_heroes','top10_heroes'),
           ('avg_sovereign_phase','avg_sovereign_phase'),('captured_count','captured_count'),
           ('coverage','coverage_percent'),('power_count','power_count'))
    # Older server SQL still provides its four original metrics.
    if any(k in left or k in right for k,_ in extra):
        spec.extend(extra)
    output=[]
    for field,key in spec:
        a,b=left.get(field),right.get(field)
        valid=lambda x: isinstance(x,(int,float)) and not isinstance(x,bool) and x>=0
        a,b=a if valid(a) else None,b if valid(b) else None
        leader=''
        # Official ranks from separate servers are not comparable.
        same_server=(left.get('server')==right.get('server'))
        if a is not None and b is not None and (field!='rank_power' or same_server):
            if a==b:
                leader=label(language,'tie')
            elif (a<b if field=='rank_power' else a>b):
                leader=alliance_title(left)
            else:
                leader=alliance_title(right)
        output.append({'key':field,'metric':label(language,key),'left':a,'right':b,'leader':leader})
    return output


def show_comparison(st, rows, language, alliances=None):
    """Browse every alliance in the shared snapshot; no extra database reads."""
    st.subheader(label(language,'rival_comparison'))
    if alliances is None:
        st.info(label(language,'activate_comparison'))
    else:
        st.caption(label(language,'rival_data_warning'))
        servers={a.get('server') for a in alliances if a.get('server') is not None}
        st.caption(label(language,'catalog_count',count=len(alliances),servers=len(servers)))
        query=st.text_input(label(language,'catalog_search'),key='alliance_catalog_search').strip().casefold()
        visible=[a for a in alliances if not query or query in alliance_title(a).casefold()]
        st.dataframe([
            {TAG:a.get('tag'), label(language,'server_label'):a.get('server'),
             'Alliance':a.get('name'), label(language,'alliance_power'):a.get('power'),
             label(language,'alliance_kills'):a.get('kills'),
             label(language,'alliance_member_count'):a.get('member_count'),
             label(language,'captured_count'):a.get('captured_count'),
             label(language,'coverage_percent'):a.get('coverage'),
             OBSERVED:a.get('observed_at')}
            for a in visible],hide_index=True,use_container_width=True,height=360)
        if len(alliances)<2:
            st.info(label(language,'no_recent_alliances'))
        else:
            options=list(range(len(alliances)))
            first_index=next((i for i,a in enumerate(alliances)
                if str(a.get('tag') or '').casefold()=='nwg' and a.get('server')==1512),0)
            second_index=next(i for i in options if i!=first_index)
            left_col,right_col=st.columns(2)
            a_idx=left_col.selectbox(label(language,'alliance_left'),options,index=first_index,
                key='dashboard_rival_left_v2',format_func=lambda i:alliance_title(alliances[i]))
            b_idx=right_col.selectbox(label(language,'alliance_right'),options,index=second_index,
                key='dashboard_rival_right_v2',format_func=lambda i:alliance_title(alliances[i]))
            if a_idx==b_idx:
                st.warning(label(language,'empty_compare'))
            else:
                left,right=alliances[a_idx],alliances[b_idx]
                metrics=comparison_metrics(left,right,language)
                header_a,header_b='A · '+alliance_title(left),'B · '+alliance_title(right)
                st.caption(label(language,'comparison_observed',
                    left=str(left.get('observed_at') or '—')[:19],
                    right=str(right.get('observed_at') or '—')[:19]))
                st.dataframe([{label(language,'comparison_metric'):r['metric'],
                    header_a:r['left'],header_b:r['right'],
                    label(language,'comparison_advantage'):r['leader'] or '—'}
                    for r in metrics],hide_index=True,use_container_width=True)
                available=[r for r in metrics if r['key']!='rank_power'
                    and r['left'] is not None and r['right'] is not None]
                if available:
                    selected=st.selectbox(label(language,'comparison_chart_metric'),
                        [r['key'] for r in available],key='dashboard_rival_chart_metric_v2',
                        format_func=lambda key:next(r['metric'] for r in available if r['key']==key))
                    chosen=next(r for r in available if r['key']==selected)
                    st.bar_chart([{'alliance':header_a,'value':chosen['left']},
                                  {'alliance':header_b,'value':chosen['right']}],
                                 x='alliance',y='value')
                else:
                    st.info(label(language,'comparison_missing_metrics'))
    with st.expander(label(language,'internal_comparison'),expanded=False):
        show_group_comparison(st,rows,language)


def show_group_comparison(st, rows, language):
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
