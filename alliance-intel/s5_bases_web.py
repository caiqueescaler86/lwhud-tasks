"""UID-free, independent, cached list of observed S5 skins."""
import json
import re
import threading
from datetime import datetime, timezone, timedelta
from functools import lru_cache
from alliance_live import AllianceReader, AllianceReadError

BRASILIA = timezone(timedelta(hours=-3))
UID = re.compile(r'(?<!\d)\d{13,20}(?!\d)')
LABELS = {
    'pt': ('Bases S5', 'Jogador', 'Aliança', 'Servidor de origem', 'Mapa observado', 'Coordenadas', 'Visto (BRT)', 'Idade (min)', 'Variante até (BRT)', 'Buscar jogador, aliança ou coordenadas', 'Todos', 'Observações das últimas (h)', 'Nenhuma base S5 confirmada recentemente. Navegue no mapa com o HUD atualizado.', 'Posições da última observação; a base pode ter se movido. Skin detectada não garante saque ou curtida disponível.', 'Consulta indisponível', 'Consultar nuvem agora', 'Cache desatualizado', 'Limite de 256 bases atingido; lista parcial.', 'Configure DS_DATABASE_URL.'),
    'en': ('S5 Bases', 'Player', 'Alliance', 'Home server', 'Observed map', 'Coordinates', 'Observed (BRT)', 'Age (min)', 'Variant until (BRT)', 'Search player, alliance or coordinates', 'All', 'Observed within (h)', 'No recently confirmed S5 bases. Explore the map with the updated HUD.', 'Last observed positions; bases may have moved. Detected skin does not guarantee available loot or likes.', 'Query unavailable', 'Refresh cloud data', 'Stale cache', '256-base limit reached; partial list.', 'Configure DS_DATABASE_URL.'),
    'zh': ('S5基地', '玩家', '联盟', '原服务器', '观察地图', '坐标', '观察时间（巴西利亚）', '间隔（分钟）', '外观有效期（巴西利亚）', '搜索玩家、联盟或坐标', '全部', '最近观察（小时）', '暂无最近确认的S5基地。请使用更新后的HUD浏览地图。', '最后观察位置，基地可能已移动。识别外观并不保证可以点赞或领取奖励。', '查询不可用', '刷新云端数据', '缓存已过期', '已达到256个基地限制，列表不完整。', '请配置 DS_DATABASE_URL。'),
    'tr': ('S5 Üsleri', 'Oyuncu', 'İttifak', 'Ana sunucu', 'Gözlenen harita', 'Koordinatlar', 'Gözlem (BRT)', 'Yaş (dk)', 'Görünüm bitişi (BRT)', 'Oyuncu, ittifak veya koordinat ara', 'Tümü', 'Son gözlem (sa)', 'Yakın zamanda doğrulanan S5 üssü yok. Güncel HUD ile haritayı gezin.', 'Son gözlenen konumlar; üs taşınmış olabilir. Görünüm, ödül veya beğeni garantisi değildir.', 'Sorgu kullanılamıyor', 'Bulutu yenile', 'Eski önbellek', '256 üs sınırı; kısmi liste.', 'DS_DATABASE_URL yapılandırın.'),
}


def labels(language):
    return LABELS.get(language, LABELS['en'])


def number(v):
    s = str(v)
    return int(s) if re.fullmatch(r'[0-9]{1,13}', s) else None


def stamp(v):
    try:
        t = datetime.fromisoformat(str(v).replace('Z', '+00:00'))
        return t.astimezone(timezone.utc) if t.tzinfo else None
    except (ValueError, TypeError, OverflowError):
        return None


def safe(v, n):
    return UID.sub('[redacted]', ''.join(c for c in str(v or '') if c.isprintable()))[:n]


def validate(value):
    if (not isinstance(value, dict) or value.get('version') != 1 or
            not isinstance(value.get('bases'), list) or len(value['bases']) > 256 or
            any(not isinstance(row, dict) for row in value['bases']) or
            len(json.dumps(value, ensure_ascii=False).encode('utf-8')) > 131072):
        raise AllianceReadError('S5-INVALID-RESPONSE')
    return value


def normalize(value, now=None):
    now = now or datetime.now(timezone.utc)
    output = []
    for r in validate(value)['bases']:
        home, map_id, x, y, expiry = (number(r.get(k)) for k in ('home_server','map_server','x','y','expires_ms'))
        seen = stamp(r.get('observed_at'))
        name = safe(r.get('name'),96)
        if (number(r.get('skin')) != 10011 or number(r.get('variant')) != 10007 or
                not name or not home or home > 999999 or not map_id or map_id > 999999 or
                x is None or x > 999 or y is None or y > 9999 or
                not expiry or not 1000000000000 <= expiry < 10000000000000 or
                expiry <= now.timestamp()*1000 or not seen or
                not now-timedelta(hours=24) <= seen <= now+timedelta(minutes=5)):
            continue
        output.append(dict(name=name, alliance=safe(r.get('alliance'),24), home=home,
                           map_id=map_id, x=x, y=y, seen=seen,
                           age=max(0,int((now-seen).total_seconds()/60)),
                           expires=datetime.fromtimestamp(expiry/1000, timezone.utc)))
    return sorted(output, key=lambda r: r['seen'], reverse=True)


class S5Reader(AllianceReader):
    sql = 'select lw_ds_private.s5_bases_snapshot()'
    validate = staticmethod(validate)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._manual_after = 0.0

    def refresh(self):
        with self.lock:
            now = self.clock()
            if now >= self._manual_after:
                self._manual_after = now + 300
                self.until = 0.0
            return self.read()


_LOCK = threading.RLock()

@lru_cache(maxsize=2)
def _reader(dsn):
    return S5Reader(dsn)


def reader(dsn):
    with _LOCK:
        return _reader(dsn)


def show(st, snapshot, language, *, stale=False, synced_at=''):
    l = labels(language)
    st.subheader(l[0])
    st.caption(l[13])
    if synced_at:
        st.caption('Sync (UTC): '+synced_at)
    if stale:
        st.warning(l[16])
    if snapshot.get('omitted'):
        st.warning(l[14]+' (S5-TOO-LARGE)')
        return
    if snapshot.get('truncated'):
        st.warning(l[17])
    rows = normalize(snapshot)
    if not rows:
        st.info(l[12])
        return
    a,b,c,d = st.columns([2,1,1,1])
    query = a.text_input(l[9], key='s5_query').strip().casefold()
    home = b.selectbox(l[3], [None]+sorted({r['home'] for r in rows}), key='s5_home', format_func=lambda v:l[10] if v is None else str(v))
    map_id = c.selectbox(l[4], [None]+sorted({r['map_id'] for r in rows}), key='s5_map', format_func=lambda v:l[10] if v is None else str(v))
    hours = d.selectbox(l[11], [1,6,12,24], index=3, key='s5_hours')
    selected = [r for r in rows if (home is None or r['home']==home) and
                (map_id is None or r['map_id']==map_id) and r['age']<hours*60 and
                (not query or query in f"{r['name']} {r['alliance']} X{r['x']} Y{r['y']} {r['x']} {r['y']}".casefold())]
    st.caption(f'{len(selected)}/{len(rows)}')
    st.dataframe([{l[1]:r['name'],l[2]:r['alliance'],l[3]:r['home'],l[4]:r['map_id'],
                   l[5]:f"X{r['x']} Y{r['y']}",l[6]:r['seen'].astimezone(BRASILIA).strftime('%d/%m/%Y %H:%M'),
                   l[7]:r['age'],l[8]:r['expires'].astimezone(BRASILIA).strftime('%d/%m/%Y %H:%M')} for r in selected],
                   hide_index=True,use_container_width=True,height=510)
