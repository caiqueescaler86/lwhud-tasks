"""Golden tasks for Last War, using the existing read-only NWG Supabase snapshot.

Data is intentionally UID-free. Local filters never make SQL calls.
"""
from __future__ import annotations

import csv
import io
from datetime import datetime, timedelta, timezone

BRASILIA = timezone(timedelta(hours=-3))
MAX_TASKS = 100
COLUMNS = ("Servidor", "Nível", "Coordenadas", "Saques", "Status", "Pronta às", "Visto (BRT)")

LABELS = {
    "pt": {
        "module": "Tarefas Douradas", "title": "Tarefas douradas · outros servidores",
        "description": "Fonte: tarefas capturadas pelo LWHUD. Sem UIDs. Ciclo reinicia às 23h de Brasília.",
        "missing_sql": "Ative as tarefas reexecutando alliance_reader_setup.sql no Supabase. O restante do site continua funcionando.",
        "missing_dsn": "Configure DS_DATABASE_URL nos Secrets para consultar as tarefas.",
        "oversize": "O retorno excedeu 128 KiB; as tarefas foram omitidas para preservar a NWG. Abra o SQL para reduzir os dados retornados.",
        "failure": "Tarefas indisponíveis ({code}). O restante do site continua funcionando.",
        "stale": "Falha na atualização: exibindo dados do cache. Verifique o horário da última observação.",
        "empty": "Nenhuma tarefa dourada externa disponível no ciclo atual. O HUD precisa capturar tarefas no jogo.",
        "observed": "{count} tarefas encontradas · cache compartilhado de 30 minutos · última observação {last}",
        "server": "Servidor", "level": "Nível", "status": "Status", "search": "Buscar coordenadas ou servidor",
        "all": "Todos", "download": "Exportar tarefas (sem UID)",
        "available": "Com saque disponível", "unstarted": "Não executada",
        "running": "Em execução", "waiting": "Ainda não pronta",
        "seen": "Visto na navegação", "unknown": "Estado não confirmado",
        "shown": "{shown} de {total} tarefas", "last": "Visto (BRT)",
    },
    "en": {
        "module": "Golden Tasks", "title": "Golden tasks · other servers",
        "description": "Source: tasks observed by LWHUD. No UIDs. Cycle resets at 23:00 Brasília time.",
        "missing_sql": "Install the updated alliance_reader_setup.sql in Supabase to enable tasks. Other modules still work.",
        "missing_dsn": "Configure DS_DATABASE_URL in Secrets to read golden tasks.",
        "oversize": "Task data was omitted because the response exceeded 128 KiB. The NWG data was preserved.",
        "failure": "Golden tasks unavailable ({code}). Other modules still work.",
        "stale": "Refresh failed: showing cached data. Check last observation time.",
        "empty": "No external golden tasks available this cycle. LWHUD must capture tasks in-game.",
        "observed": "{count} tasks · shared 30-minute cache · last observed {last}",
        "server": "Server", "level": "Level", "status": "Status", "search": "Search coordinates or server",
        "all": "All", "download": "Export tasks (no UID)",
        "available": "Loot available", "unstarted": "Not started",
        "running": "In progress", "waiting": "Not ready yet",
        "seen": "Seen on map", "unknown": "Unconfirmed status",
        "shown": "{shown} of {total} tasks", "last": "Observed (BRT)",
    },
    "zh": {
        "module": "金色任务", "title": "金色任务 · 其他服务器",
        "description": "来自 LWHUD 采集的数据，不包含 UID。巴西利亚时间 23:00 重置。",
        "missing_sql": "请在 Supabase 重新执行 alliance_reader_setup.sql 以启用任务。",
        "missing_dsn": "请在 Secrets 配置 DS_DATABASE_URL。",
        "oversize": "响应超过 128 KiB，任务数据已省略，NWG 数据仍保留。",
        "failure": "任务暂不可用（{code}）。其他模块正常。",
        "stale": "刷新失败，当前显示缓存数据。",
        "empty": "当前周期没有可用的跨服金色任务。",
        "observed": "{count} 个任务 · 共享缓存 30 分钟 · 最近记录 {last}",
        "server": "服务器", "level": "等级", "status": "状态", "search": "搜索坐标或服务器",
        "all": "全部", "download": "导出任务（不含 UID）",
        "available": "可掠夺", "unstarted": "未开始",
        "running": "进行中", "waiting": "尚未就绪",
        "seen": "地图已发现", "unknown": "状态未确认",
        "shown": "{shown}/{total} 个任务", "last": "记录时间（BRT）",
    },
    "tr": {
        "module": "Altın Görevler", "title": "Altın görevler · diğer sunucular",
        "description": "LWHUD tarafından gözlenen görevler. UID yok. Brasília saati 23:00'te sıfırlanır.",
        "missing_sql": "Görevleri etkinleştirmek için Supabase'de alliance_reader_setup.sql dosyasını yeniden çalıştırın.",
        "missing_dsn": "Secrets içine DS_DATABASE_URL yapılandırın.",
        "oversize": "Yanıt 128 KiB sınırını aştığı için görevler çıkarıldı; NWG verileri korundu.",
        "failure": "Görevler kullanılamıyor ({code}). Diğer modüller çalışıyor.",
        "stale": "Yenileme başarısız: önbellekteki veriler gösteriliyor.",
        "empty": "Bu döngüde başka sunuculardan kullanılabilir altın görev yok.",
        "observed": "{count} görev · ortak 30 dakikalık önbellek · son gözlem {last}",
        "server": "Sunucu", "level": "Seviye", "status": "Durum", "search": "Koordinat veya sunucu ara",
        "all": "Tümü", "download": "Görevleri dışa aktar (UID yok)",
        "available": "Yağma mevcut", "unstarted": "Başlamadı",
        "running": "Devam ediyor", "waiting": "Henüz hazır değil",
        "seen": "Haritada görüldü", "unknown": "Durum doğrulanmadı",
        "shown": "{shown}/{total} görev", "last": "Gözlem (BRT)",
    },
}
STATUS_KEYS = {
    "Com saque disponível": "available", "Não executada": "unstarted",
    "Em execução": "running", "Ainda não pronta": "waiting",
    "Visto na navegação": "seen", "Estado não confirmado": "unknown",
}


def label(language, key, **values):
    dictionary = LABELS.get(language, LABELS["en"])
    return dictionary[key].format(**values)


def _num(value):
    if isinstance(value, bool) or value is None:
        return None
    s = str(value).strip()
    return int(s) if s.isascii() and s.isdecimal() and len(s) <= 6 else None


def _timestamp(value):
    if not isinstance(value, str) or len(value) > 55:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.astimezone(timezone.utc) if parsed.tzinfo else None
    except (ValueError, OverflowError):
        return None


def task_cutoff(now=None):
    local = (now or datetime.now(timezone.utc)).astimezone(BRASILIA)
    boundary = local.replace(hour=23, minute=0, second=0, microsecond=0)
    if local < boundary:
        boundary -= timedelta(days=1)
    return boundary.astimezone(timezone.utc)


def normalize_golden_tasks(snapshot, now=None):
    """Whitelist tasks, exclude home server, stale cycle and exhausted tasks."""
    if not isinstance(snapshot, dict):
        return None
    if "golden_tasks" not in snapshot:  # Existing database function has not been upgraded.
        return None
    values = snapshot["golden_tasks"]
    if not isinstance(values, list) or len(values) > MAX_TASKS:
        raise ValueError("GOLDEN-INVALID-RESPONSE")
    now = now or datetime.now(timezone.utc)
    cutoff = task_cutoff(now)
    unique = {}
    for obj in values:
        if not isinstance(obj, dict):
            raise ValueError("GOLDEN-INVALID-RESPONSE")
        server, level = _num(obj.get("server")), _num(obj.get("level"))
        x, y = _num(obj.get("x")), _num(obj.get("y"))
        used, maximum = _num(obj.get("steals_used")), _num(obj.get("steals_max"))
        seen = _timestamp(obj.get("observed_at"))
        if (server is None or server == 1512 or server <= 0 or level not in (5, 6, 7)
                or x is None or y is None or x > 9999 or y > 9999
                or seen is None or seen < cutoff or seen > now + timedelta(minutes=5)):
            continue
        if maximum is None or not 1 <= maximum <= 20:
            maximum = 3
        if used is not None and (used > maximum or used == maximum):
            continue
        raw = str(obj.get("task_status") or "unknown")[:64]
        ready = _timestamp(obj.get("ready_at_utc"))
        if ready and ready <= now and raw in ("Não executada", "Em execução", "Ainda não pronta"):
            raw = "Com saque disponível"
        elif raw == "unknown":
            raw = "Visto na navegação" if used is not None else "Estado não confirmado"
        if raw not in STATUS_KEYS:
            raw = "Estado não confirmado"
        key = (server, x, y, level)
        row = {
            "server": server, "level": level, "x": x, "y": y,
            "steals_used": used, "steals_max": maximum,
            "status_key": STATUS_KEYS[raw],
            "ready_at": ready, "observed_at": seen,
        }
        if key not in unique or unique[key]["observed_at"] < seen:
            unique[key] = row
    return sorted(unique.values(), key=lambda row: row["observed_at"], reverse=True)


def task_display(row, language):
    used = row["steals_used"]
    stamps = row["observed_at"].astimezone(BRASILIA)
    ready = row["ready_at"].astimezone(BRASILIA) if row["ready_at"] else None
    return {
        "Servidor": f"#{row['server']}",
        "Nível": row["level"],
        "Coordenadas": f"X{row['x']} Y{row['y']}",
        "Saques": f"{used}/{row['steals_max']}" if used is not None else "—",
        "Status": label(language, row["status_key"]),
        "Pronta às": ready.strftime("%d/%m %H:%M") if ready else "—",
        "Visto (BRT)": stamps.strftime("%d/%m %H:%M"),
    }


def csv_export(rows, language):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=COLUMNS, delimiter=";")
    writer.writeheader()
    for row in rows:
        writer.writerow(task_display(row, language))
    return ("\ufeff" + out.getvalue()).encode("utf-8")


def show_golden_tasks(st, snapshot, language, *, stale=False):
    st.subheader(label(language, "title"))
    st.caption(label(language, "description"))
    try:
        tasks = normalize_golden_tasks(snapshot)
    except ValueError:
        st.warning(label(language, "failure", code="GOLDEN-INVALID-RESPONSE"))
        return
    if tasks is None:
        st.warning(label(language, "missing_sql"))
        return
    if stale:
        st.warning(label(language, "stale"))
    if snapshot.get("golden_tasks_omitted"):
        st.warning(label(language, "oversize"))
        return
    if not tasks:
        st.info(label(language, "empty"))
        return
    latest = tasks[0]["observed_at"].astimezone(BRASILIA).strftime("%d/%m %H:%M")
    st.caption(label(language, "observed", count=len(tasks), last=latest))
    a, b, c, d = st.columns([2, 1, 1, 1])
    query = a.text_input(label(language, "search"), key="gold_task_search")
    server = b.selectbox(label(language, "server"), [None] + sorted({r["server"] for r in tasks}),
                         key="gold_task_server", format_func=lambda v: label(language, "all") if v is None else f"#{v}")
    level = c.selectbox(label(language, "level"), [None, 5, 6, 7],
                        key="gold_task_level", format_func=lambda v: label(language, "all") if v is None else str(v))
    statuses = sorted({r["status_key"] for r in tasks})
    status = d.selectbox(label(language, "status"), [None] + statuses,
                         key="gold_task_status", format_func=lambda v: label(language, "all") if v is None else label(language, v))
    selected = [
        row for row in tasks
        if (server is None or row["server"] == server)
        and (level is None or row["level"] == level)
        and (status is None or row["status_key"] == status)
        and (not query or query.casefold() in (
            f"#{row['server']} X{row['x']} Y{row['y']} {row['x']} {row['y']}"
        ).casefold())
    ]
    st.caption(label(language, "shown", shown=len(selected), total=len(tasks)))
    st.dataframe([task_display(row, language) for row in selected],
                 hide_index=True, use_container_width=True, height=510)
    st.download_button(label(language, "download"), data=csv_export(selected, language),
                       file_name="golden_tasks_external.csv", mime="text/csv",
                       key="golden_tasks_download")
