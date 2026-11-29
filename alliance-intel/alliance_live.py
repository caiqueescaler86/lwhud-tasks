"""NWG members and all captured alliance aggregates. Uses the existing DS database login, never the browser.

No scheduled polling, new secrets, storage writes, player UIDs or Groq data transfers.
"""
from __future__ import annotations

import copy
import json
import re
import tempfile
import threading
import time
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

TTL_SECONDS = 1800
MAX_DAILY_READS = 48
MAX_RESPONSE_BYTES = 131072
MAX_PLAYERS = 200
SQL = "select lw_ds_private.nwg_alliance_snapshot()"


class AllianceReadError(RuntimeError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def error_code(exc):
    """Only return a stable code; errors may contain the secret DSN."""
    if isinstance(exc, AllianceReadError):
        return exc.code
    state = str(getattr(exc, 'sqlstate', '') or '')
    if state in ('42501',):
        return 'ALLIANCE-PERMISSION'
    if state in ('42883', '42P01', '3F000', '42703'):
        return 'ALLIANCE-SETUP'
    if state in ('28P01', '28000'):
        return 'ALLIANCE-AUTH'
    if state in ('57014',):
        return 'ALLIANCE-TIMEOUT'
    if state.startswith('08'):
        return 'ALLIANCE-NETWORK'
    if isinstance(exc, (TimeoutError, ConnectionError, OSError)):
        return 'ALLIANCE-NETWORK'
    return 'ALLIANCE-UNAVAILABLE'


def validate_snapshot(value):
    if not isinstance(value, dict) or value.get('source') not in ('roster', 'identities'):
        raise AllianceReadError('ALLIANCE-INVALID-RESPONSE')
    players = value.get('players')
    if (not isinstance(players, list) or len(players) > MAX_PLAYERS
            or any(not isinstance(item, dict) for item in players)):
        raise AllianceReadError('ALLIANCE-INVALID-RESPONSE')
    if not isinstance(value.get('snapshot_at'), (str, type(None))):
        raise AllianceReadError('ALLIANCE-INVALID-RESPONSE')
    if len(json.dumps(value, ensure_ascii=False).encode('utf-8')) > MAX_RESPONSE_BYTES:
        raise AllianceReadError('ALLIANCE-TOO-LARGE')
    return value


def normalize_members(snapshot):
    """Whitelisted display fields only: never retain or render player UIDs."""
    from core import FIELDS, safe_text
    result = []
    for item in validate_snapshot(snapshot)['players']:
        row = {field: safe_text(item.get(field), 96 if field == 'Jogador' else 120)
               for field in FIELDS}
        if row['Jogador'] and row['Jogador'] != '—':
            result.append(row)
    return result


# Version 2 uses compact rows to preserve the existing snapshot byte limit.
ALLIANCE_COLUMNS = (
    'tag','name','server','power','kills','member_count','rank_power','observed_at',
    'captured_count','power_count','captured_power','avg_power','top10_power',
    'top20_power','top10_kills','top10_heroes','avg_sovereign_phase',
)
ALLIANCE_NUMBERS = (
    'power','kills','member_count','rank_power','captured_count','power_count',
    'captured_power','avg_power','top10_power','top20_power','top10_kills','top10_heroes',
)


def normalize_alliances(snapshot):
    """All retained identifiable alliances; the byte budget is the only limit.

    None signals old SQL without comparison. An explicit omission flag is
    displayed by the caller rather than presenting a truncated catalog as all.
    """
    from core import safe_text
    validate_snapshot(snapshot)
    if 'alliances' not in snapshot:
        return None
    items = snapshot['alliances']
    version = snapshot.get('alliance_catalog_version', 1)
    if not isinstance(items, list) or version not in (1,2):
        raise AllianceReadError('ALLIANCE-INVALID-RESPONSE')
    if version == 2:
        if any(not isinstance(row,list) or len(row)!=len(ALLIANCE_COLUMNS) for row in items):
            raise AllianceReadError('ALLIANCE-INVALID-RESPONSE')
        if not snapshot.get('alliances_omitted') and snapshot.get('alliances_total') != len(items):
            raise AllianceReadError('ALLIANCE-INVALID-RESPONSE')
        items = [dict(zip(ALLIANCE_COLUMNS,row)) for row in items]
    elif any(not isinstance(row,dict) for row in items):
        raise AllianceReadError('ALLIANCE-INVALID-RESPONSE')

    def number(value):
        if isinstance(value, bool) or value is None:
            return None
        text = str(value)
        if not text.isascii() or not text.isdecimal() or len(text)>22:
            return None
        return int(text)

    def decimal(value):
        import math
        if isinstance(value,bool):
            return None
        try:
            n=float(value)
        except (ValueError,TypeError,OverflowError):
            return None
        return round(n,2) if math.isfinite(n) and 0<=n<=1000000 else None

    cleaned=[]
    for row in items:
        server=number(row.get('server'))
        server=server if server is not None and 0<server<=999999 else None
        tag=safe_text(row.get('tag'),24)
        name=safe_text(row.get('name'),80)
        if not tag and not name:
            continue
        item={'tag':tag,'name':name,'server':server,
              'observed_at':safe_text(row.get('observed_at'),48)}
        for key in ALLIANCE_NUMBERS:
            item[key]=number(row.get(key))
        item['avg_sovereign_phase']=decimal(row.get('avg_sovereign_phase'))
        reported,captured=item['member_count'],item['captured_count']
        item['coverage']=(round(100*captured/reported,2)
                          if reported and captured is not None else None)
        cleaned.append(item)
    return cleaned


class AllianceReader:
    """Shared 30-minute cache and 48-read/day guard, per Streamlit process."""
    def __init__(self, dsn, connector=None, ca_loader=None, *, clock=None, utc_now=None):
        parsed = urlparse(dsn)
        if (parsed.scheme not in ('postgres', 'postgresql') or not parsed.hostname
                or not re.fullmatch(r'[a-z0-9-]+\.pooler\.supabase\.com', parsed.hostname)
                or not re.fullmatch(r'lw_ds_streamlit_reader\.[a-z0-9]+', parsed.username or '')
                or not parsed.password or parsed.port != 5432 or parsed.path != '/postgres'
                or parsed.query or parsed.fragment):
            raise AllianceReadError('ALLIANCE-CONFIG')
        self.dsn = dsn
        self.connector = connector
        self.ca_loader = ca_loader
        self.clock = clock or time.monotonic
        self.utc_now = utc_now or (lambda: datetime.now(timezone.utc))
        self.lock = threading.RLock()
        self.day = None
        self.attempts = 0
        self.until = 0.0
        self.cached = None
        self.status = 'empty'
        self.reason = ''
        self.synced_at = ''

    def _fetch(self):
        connector = self.connector
        if connector is None:
            import psycopg
            connector = psycopg.connect
        ca_loader = self.ca_loader
        if ca_loader is None:
            from ds_web import supabase_ca_pem
            ca_loader = supabase_ca_pem
        with tempfile.TemporaryDirectory(prefix='nwg-ca-') as folder:
            ca_path = Path(folder) / 'supabase-ca.crt'
            ca_path.write_bytes(ca_loader())
            with connector(self.dsn, sslmode='verify-full', sslrootcert=str(ca_path),
                           connect_timeout=8, autocommit=True, prepare_threshold=None) as conn:
                with conn.cursor() as cur:
                    cur.execute("set statement_timeout='8s'")
                    cur.execute(SQL)
                    row = cur.fetchone()
        return row[0] if row else None

    def read(self):
        with self.lock:
            now = self.utc_now().astimezone(timezone.utc)
            if self.day != now.date():
                self.day = now.date()
                self.attempts = 0
            if self.clock() < self.until:
                if self.cached is not None:
                    return copy.deepcopy(self.cached)
                raise AllianceReadError(self.reason or 'ALLIANCE-UNAVAILABLE')
            if self.attempts >= MAX_DAILY_READS:
                self.status = 'stale' if self.cached is not None else 'error'
                self.reason = 'ALLIANCE-DAILY-LIMIT'
                if self.cached is not None:
                    return copy.deepcopy(self.cached)
                raise AllianceReadError(self.reason)
            self.attempts += 1
            try:
                value = validate_snapshot(self._fetch())
                self.cached = copy.deepcopy(value)
                self.status = 'fresh'
                self.reason = ''
                self.synced_at = now.isoformat(timespec='seconds')
                return copy.deepcopy(self.cached)
            except Exception as exc:
                self.reason = error_code(exc)
                self.status = 'stale' if self.cached is not None else 'error'
                if self.cached is not None:
                    return copy.deepcopy(self.cached)
                raise AllianceReadError(self.reason) from None
            finally:
                # Applies to failures too: repeated browser refreshes cannot flood Supabase.
                self.until = self.clock() + TTL_SECONDS


_READER_LOCK = threading.RLock()


@lru_cache(maxsize=2)
def _reader(dsn):
    return AllianceReader(dsn)


def reader(dsn):
    with _READER_LOCK:
        return _reader(dsn)
