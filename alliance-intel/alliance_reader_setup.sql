-- One-time, server-side NWG reader for Alliance Intel on Streamlit.
-- Run in the SAME Supabase project used by DS_DATABASE_URL.
-- No new tables, no cron, no writes, no public REST access and no secrets here.
-- The existing lw_ds_streamlit_reader gets EXECUTE on this fixed-scope function only.
-- Returns no UIDs, raw source payloads or credentials.
-- Other alliances: every retained, identifiable captured alliance across servers.
-- Golden tasks: sanitized task metadata from other servers. No player or task UIDs.
BEGIN;
DO $checks$
BEGIN
  IF to_regrole('lw_ds_streamlit_reader') IS NULL THEN
    RAISE EXCEPTION 'Install ds_reader_setup.sql first (reader role missing)';
  END IF;
  IF to_regnamespace('lw_ds_private') IS NULL
     OR to_regclass('public.lw_hud_identity_fields') IS NULL
     OR to_regclass('public.lw_intel_observations') IS NULL
     OR to_regclass('public.lw_hud_current_records') IS NULL
     OR to_regprocedure('lw_maintenance.task_cutoff(timestamptz)') IS NULL THEN
    RAISE EXCEPTION 'Expected DS and LWHUD database setup is missing';
  END IF;
END;
$checks$;

CREATE OR REPLACE FUNCTION lw_ds_private.nwg_alliance_snapshot()
RETURNS jsonb
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $function$
WITH
  -- The current identity projection has the last observed NWG and server for
  -- each UID. Recover the stable alliance_id to match al.rank packets, which
  -- do not carry the alliance tag or home server in every member row.
  nwg_profiles AS MATERIALIZED (
    SELECT tag.entity_uid AS uid, tag.observed_at AS tag_seen,
           aid.value #>> '{}' AS alliance_id,
           srv.value #>> '{}' AS server_id
    FROM public.lw_hud_identity_fields tag
    LEFT JOIN public.lw_hud_identity_fields aid
      ON aid.entity_uid = tag.entity_uid AND aid.field = 'alliance_id'
    LEFT JOIN public.lw_hud_identity_fields srv
      ON srv.entity_uid = tag.entity_uid AND srv.field = 'server_id'
    WHERE tag.field = 'alliance_tag'
      AND upper(btrim(tag.value #>> '{}')) = 'NWG'
    ORDER BY tag.observed_at DESC
    LIMIT 200
  ),
  target AS (
    SELECT alliance_id
    FROM nwg_profiles
    WHERE server_id = '1512' AND alliance_id IS NOT NULL AND alliance_id <> ''
    GROUP BY alliance_id
    ORDER BY count(*) DESC, max(tag_seen) DESC
    LIMIT 1
  ),
  latest_capture AS (
    SELECT o.observer_id, o.observed_at AS captured_at,
           o.payload ->> 'alliance_id' AS alliance_id
    FROM public.lw_intel_observations o
    JOIN target t ON (o.payload ->> 'alliance_id') = t.alliance_id
    WHERE o.kind = 'alliance_member'
      AND o.source_command = 'al.rank'
      AND o.payload ->> 'roster_complete' = 'true'
      AND o.observed_at >= now() - interval '24 hours'
    ORDER BY o.observed_at DESC, o.id DESC
    LIMIT 1
  ),
  -- Take only one observer's newest short capture window; never mix older
  -- rosters to manufacture 100 current members. The UI reports this source.
  recent_members AS (
    SELECT DISTINCT ON (o.payload ->> 'player_uid')
           o.payload ->> 'player_uid' AS uid,
           o.payload AS roster, o.observed_at AS observed_at
    FROM public.lw_intel_observations o
    JOIN latest_capture c ON o.observer_id = c.observer_id
     AND o.payload ->> 'alliance_id' = c.alliance_id
    WHERE o.kind = 'alliance_member'
      AND o.source_command = 'al.rank'
      AND o.payload ->> 'roster_complete' = 'true'
      AND nullif(o.payload ->> 'player_uid','') IS NOT NULL
      AND o.observed_at BETWEEN c.captured_at - interval '15 seconds' AND c.captured_at
    ORDER BY o.payload ->> 'player_uid', o.observed_at DESC, o.id DESC
    LIMIT 200
  ),
  selected AS (
    SELECT uid, roster, observed_at FROM recent_members
    UNION ALL
    -- If raw al.rank history expired (24-hour retention), profiles provide a
    -- best-effort list. The UI MUST label this non-authoritative fallback.
    SELECT p.uid, NULL::jsonb AS roster, p.tag_seen AS observed_at
    FROM nwg_profiles p
    WHERE NOT EXISTS (SELECT 1 FROM latest_capture)
      AND (
        p.alliance_id = (SELECT t.alliance_id FROM target t)
        OR (NOT EXISTS (SELECT 1 FROM target) AND p.server_id = '1512')
      )
  ),
  hydrated AS (
    SELECT s.roster, s.observed_at, i.details, i.details_seen
    FROM selected s
    LEFT JOIN LATERAL (
      SELECT jsonb_object_agg(f.field, f.value) AS details,
             max(f.observed_at) AS details_seen
      FROM public.lw_hud_identity_fields f
      WHERE f.entity_uid = s.uid
        AND f.field IN (
          'name','alliance_name','alliance_rank','career_type','career_lv',
          'total_power','kills','level','hero_power','unit_power'
        )
    ) i ON true
  ),
  display_rows AS (
    SELECT jsonb_build_object(
      'Tag', 'NWG',
      'Aliança conhecida', coalesce(nullif(h.details ->> 'alliance_name',''), 'NWG'),
      'Servidor', '1512',
      'Jogador', left(coalesce(nullif(h.roster ->> 'name',''),
                              nullif(h.details ->> 'name',''), ''), 96),
      'Cargo', CASE WHEN coalesce(h.roster ->> 'alliance_rank',
                                 h.details ->> 'alliance_rank') ~ '^[1-5]$'
                    THEN 'R' || coalesce(h.roster ->> 'alliance_rank',
                                          h.details ->> 'alliance_rank')
                    ELSE '' END,
      'Profissão (código)', CASE WHEN h.details ->> 'career_type' ~ '^[0-9]{1,3}$'
                          THEN 'Tipo ' || (h.details ->> 'career_type') ELSE '' END,
      'Nível profissão', coalesce(h.details ->> 'career_lv', ''),
      'Total Power', coalesce(h.roster ->> 'total_power', h.details ->> 'total_power',''),
      'Kills', coalesce(h.roster ->> 'kills', h.details ->> 'kills',''),
      'HQ', coalesce(h.roster ->> 'level', h.details ->> 'level',''),
      'Hero Total Power', coalesce(h.details ->> 'hero_power', ''),
      'Poder tropa', coalesce(h.details ->> 'unit_power', ''),
      'Status', CASE WHEN EXISTS (SELECT 1 FROM latest_capture)
                     THEN 'Atual' ELSE 'Perfil observado' END,
      'Última obs.', to_char(coalesce(h.observed_at, h.details_seen) AT TIME ZONE 'UTC',
                             'DD/MM/YYYY HH24:MI')
    ) AS player
    FROM hydrated h
    WHERE nullif(coalesce(nullif(h.roster ->> 'name',''),
                              h.details ->> 'name'),'') IS NOT NULL
  ),
  -- Read retained records, without a server restriction or top-N cutoff.
  -- Metadata from explicit alliance observations is authoritative for server
  -- and name; player-server locations must not rename an alliance.
  c_records AS MATERIALIZED (
    SELECT DISTINCT ON (id) id, observed_at, entity_uid, kind, payload
    FROM (
      SELECT id, observed_at, entity_uid, kind, payload
      FROM public.lw_hud_current_records
      WHERE kind IN ('alliance','alliance_rank','alliance_member','player_rank')
      UNION ALL
      SELECT id, observed_at, entity_uid, kind, payload
      FROM public.lw_intel_observations
      WHERE kind IN ('alliance','alliance_rank')
    ) r
    ORDER BY id, observed_at DESC
  ),
  c_fields AS (
    SELECT id,observed_at,kind,payload,
      coalesce(nullif(btrim(payload->>'alliance_id'),''),
        CASE WHEN kind IN ('alliance','alliance_rank')
          AND nullif(btrim(coalesce(payload->>'alliance_tag',payload->>'abbr','')),'') IS NULL
          THEN nullif(entity_uid,'') END) AS aid,
      CASE WHEN coalesce(payload->>'alliance_server_id',payload->>'server_id') ~ '^[0-9]{1,6}$'
           THEN coalesce(payload->>'alliance_server_id',payload->>'server_id')::integer END AS server,
      nullif(left(btrim(coalesce(nullif(payload->>'alliance_tag',''),payload->>'abbr','')),24),'') AS tag,
      nullif(left(btrim(coalesce(nullif(payload->>'alliance_name',''),
             CASE WHEN kind='alliance' THEN payload->>'name' END,'')),80),'') AS name
    FROM c_records
  ),
  c_explicit AS (
    SELECT aid,
      (array_agg(server ORDER BY (kind='alliance') DESC, observed_at DESC,id DESC)
        FILTER(WHERE server>0 AND kind IN ('alliance','alliance_rank')))[1] AS server,
      (array_agg(tag ORDER BY (kind='alliance') DESC, observed_at DESC,id DESC)
        FILTER(WHERE tag IS NOT NULL AND kind IN ('alliance','alliance_rank')))[1] AS tag
    FROM c_fields WHERE aid IS NOT NULL GROUP BY aid
  ),
  -- Resolve tag-only observations only when the server/tag maps unambiguously
  -- to one known alliance ID. Keep identical tags on different servers apart.
  c_alias AS (
    SELECT server,lower(tag) AS tag,min(aid) AS aid
    FROM c_explicit WHERE server>0 AND tag IS NOT NULL
    GROUP BY server,lower(tag) HAVING count(*)=1
  ),
  c_keyed AS (
    SELECT f.*,
      coalesce(f.aid,a.aid) AS resolved_id,
      coalesce(e.server,f.server) AS home_server,
      coalesce(e.tag,f.tag) AS home_tag
    FROM c_fields f
    LEFT JOIN c_alias a ON f.aid IS NULL AND a.server=f.server AND a.tag=lower(f.tag)
    LEFT JOIN c_explicit e ON e.aid=coalesce(f.aid,a.aid)
    WHERE f.aid IS NOT NULL OR (f.server>0 AND f.tag IS NOT NULL)
  ),
  c_values AS MATERIALIZED (
    SELECT coalesce('id:'||resolved_id,'tag:'||home_server::text||':'||lower(home_tag)) AS akey,
      id,observed_at,kind,home_server AS server,home_tag AS tag,name,
      CASE WHEN kind='alliance' AND payload->>'current_power' ~ '^[0-9]{1,18}$'
           THEN (payload->>'current_power')::bigint END AS power,
      CASE WHEN kind='alliance' AND payload->>'kills' ~ '^[0-9]{1,18}$'
           THEN (payload->>'kills')::bigint END AS kills,
      CASE WHEN kind='alliance' AND payload->>'member_count' ~ '^[0-9]{1,4}$'
           THEN (payload->>'member_count')::integer END AS member_count,
      CASE WHEN kind='alliance_rank' AND payload->>'ranking_key'='alliance_power'
                 AND payload->>'rank_position' ~ '^[0-9]{1,5}$'
           THEN (payload->>'rank_position')::integer END AS rank_power,
      CASE WHEN kind IN ('alliance_member','player_rank') THEN
           nullif(coalesce(payload->>'player_uid',payload->>'uid'),'') END AS player_uid,
      CASE WHEN kind IN ('alliance_member','player_rank') AND payload->>'total_power' ~ '^[0-9]{1,18}$'
           THEN (payload->>'total_power')::numeric END AS member_power,
      CASE WHEN kind IN ('alliance_member','player_rank') AND payload->>'kills' ~ '^[0-9]{1,18}$'
           THEN (payload->>'kills')::numeric END AS member_kills,
      CASE WHEN kind IN ('alliance_member','player_rank') AND payload->>'hero_power' ~ '^[0-9]{1,18}$'
           THEN (payload->>'hero_power')::numeric END AS member_hero,
      CASE WHEN kind IN ('alliance_member','player_rank') AND payload->>'sovereign_phase' ~ '^[0-9]{1,6}$'
           THEN (payload->>'sovereign_phase')::numeric END AS sovereign
    FROM c_keyed
  ),
  c_grouped AS (
    SELECT akey,
      (array_agg(server ORDER BY (kind IN ('alliance','alliance_rank')) DESC,observed_at DESC,id DESC)
        FILTER(WHERE server>0))[1] AS server,
      (array_agg(tag ORDER BY (kind IN ('alliance','alliance_rank')) DESC,observed_at DESC,id DESC)
        FILTER(WHERE tag IS NOT NULL))[1] AS tag,
      (array_agg(name ORDER BY (kind='alliance') DESC,observed_at DESC,id DESC)
        FILTER(WHERE name IS NOT NULL))[1] AS name,
      (array_agg(power ORDER BY observed_at DESC,id DESC) FILTER(WHERE power IS NOT NULL))[1] AS power,
      (array_agg(kills ORDER BY observed_at DESC,id DESC) FILTER(WHERE kills IS NOT NULL))[1] AS kills,
      (array_agg(member_count ORDER BY observed_at DESC,id DESC) FILTER(WHERE member_count IS NOT NULL))[1] AS member_count,
      (array_agg(rank_power ORDER BY observed_at DESC,id DESC) FILTER(WHERE rank_power IS NOT NULL))[1] AS rank_power,
      max(observed_at) AS observed_at
    FROM c_values WHERE akey IS NOT NULL GROUP BY akey
  ),
  -- Observed members, not authoritative rosters. One latest association per
  -- player; only facts captured for that association contribute to its totals.
  c_latest_members AS (
    SELECT DISTINCT ON (player_uid) player_uid,akey
    FROM c_values WHERE player_uid IS NOT NULL AND akey IS NOT NULL
    ORDER BY player_uid,observed_at DESC,id DESC
  ),
  c_member_facts AS (
    SELECT v.akey,v.player_uid,
      (array_agg(v.member_power ORDER BY v.observed_at DESC,v.id DESC) FILTER(WHERE v.member_power IS NOT NULL))[1] AS power,
      (array_agg(v.member_kills ORDER BY v.observed_at DESC,v.id DESC) FILTER(WHERE v.member_kills IS NOT NULL))[1] AS kills,
      (array_agg(v.member_hero ORDER BY v.observed_at DESC,v.id DESC) FILTER(WHERE v.member_hero IS NOT NULL))[1] AS hero,
      (array_agg(v.sovereign ORDER BY v.observed_at DESC,v.id DESC) FILTER(WHERE v.sovereign IS NOT NULL))[1] AS sovereign
    FROM c_values v JOIN c_latest_members m ON m.player_uid=v.player_uid AND m.akey=v.akey
    GROUP BY v.akey,v.player_uid
  ),
  c_ranked AS (
    SELECT *,row_number() OVER(PARTITION BY akey ORDER BY power DESC NULLS LAST,player_uid) AS position
    FROM c_member_facts
  ),
  c_metrics AS (
    SELECT akey,count(*) AS captured_count,count(power) AS power_count,
      sum(power) AS captured_power,round(avg(power)) AS avg_power,
      sum(power) FILTER(WHERE position<=10) AS top10_power,
      sum(power) FILTER(WHERE position<=20) AS top20_power,
      sum(kills) FILTER(WHERE position<=10 AND power IS NOT NULL) AS top10_kills,
      sum(hero) FILTER(WHERE position<=10 AND power IS NOT NULL) AS top10_heroes,
      round(avg(sovereign),2) AS avg_sovereign_phase
    FROM c_ranked GROUP BY akey
  ),
  -- Compact fixed-order rows leave more room under the existing 128 KiB cap.
  -- No player identifiers, raw observations or alliance IDs leave the database.
  c_output AS (
    SELECT count(*) AS total,coalesce(jsonb_agg(jsonb_build_array(
      g.tag,g.name,g.server,g.power,g.kills,g.member_count,g.rank_power,g.observed_at::text,
      m.captured_count,m.power_count,m.captured_power,m.avg_power,m.top10_power,
      m.top20_power,m.top10_kills,m.top10_heroes,m.avg_sovereign_phase
    ) ORDER BY g.power DESC NULLS LAST,g.observed_at DESC,g.akey),'[]'::jsonb) AS alliances
    FROM c_grouped g LEFT JOIN c_metrics m USING(akey)
    WHERE g.tag IS NOT NULL OR g.name IS NOT NULL
  ),
  -- Single bounded lookup of golden tasks from the current-state projection.
  -- Current game cycle begins at 23:00 America/Sao_Paulo each day.
  g_source AS MATERIALIZED (
    SELECT r.id, r.observed_at, r.payload
    FROM public.lw_hud_current_records r
    WHERE r.kind='task'
      AND r.observed_at >= lw_maintenance.task_cutoff(now())
      AND r.payload->>'level' IN ('5','6','7')
      AND r.payload->>'server_id' ~ '^[0-9]{1,6}$'
      AND r.payload->>'server_id' <> '1512'
      AND r.payload->>'x' ~ '^[0-9]{1,4}$'
      AND r.payload->>'y' ~ '^[0-9]{1,4}$'
      AND nullif(r.payload->>'point_id','') IS NOT NULL
      AND nullif(r.payload->>'cfg_id','') IS NOT NULL
    ORDER BY r.observed_at DESC,r.id DESC LIMIT 300
  ),
  g_distinct AS (
    SELECT DISTINCT ON (payload->>'server_id',payload->>'point_id',payload->>'cfg_id')
      observed_at,id,payload
    FROM g_source
    ORDER BY payload->>'server_id',payload->>'point_id',payload->>'cfg_id',
             observed_at DESC,id DESC
  ),
  g_typed AS (
    SELECT observed_at,payload,
      CASE WHEN payload->>'steals_used' ~ '^[0-9]{1,2}$'
           THEN (payload->>'steals_used')::integer END AS used,
      CASE WHEN payload->>'steals_max' ~ '^([1-9]|1[0-9]|20)$'
           THEN (payload->>'steals_max')::integer ELSE 3 END AS maximum
    FROM g_distinct
  ),
  g_recent AS (
    SELECT * FROM g_typed
    WHERE used IS NULL OR used < maximum
    ORDER BY observed_at DESC LIMIT 100
  ),
  g_output AS (
    SELECT coalesce(jsonb_agg(jsonb_build_object(
      'server',payload->>'server_id',
      'level',payload->>'level',
      'x',payload->>'x','y',payload->>'y',
      'steals_used',used,'steals_max',maximum,
      'task_status',left(coalesce(payload->>'task_status','unknown'),64),
      'ready_at_utc',left(coalesce(payload->>'ready_at_utc',''),48),
      'observed_at',observed_at::text
    ) ORDER BY observed_at DESC),'[]'::jsonb) AS tasks
    FROM g_recent
  ),
  output AS (
    SELECT jsonb_build_object(
      'source', CASE WHEN EXISTS(SELECT 1 FROM latest_capture)
                     THEN 'roster' ELSE 'identities' END,
      'snapshot_at', coalesce(
        (SELECT captured_at::text FROM latest_capture),
        (SELECT max(tag_seen)::text FROM nwg_profiles), ''),
      'alliance', 'NWG', 'server', 1512,
      'alliance_catalog_version', 2,
      'alliances_total', (SELECT total FROM c_output),
      'alliances', (SELECT alliances FROM c_output),
      'golden_tasks', (SELECT tasks FROM g_output),
      'golden_task_cycle', lw_maintenance.task_cutoff(now())::text,
      'players', coalesce(jsonb_agg(player ORDER BY player ->> 'Jogador'), '[]'::jsonb)
    ) AS doc
    FROM display_rows
  )
SELECT CASE
         WHEN octet_length(doc::text) <= 131072 THEN doc
         WHEN octet_length(jsonb_set(doc, '{alliances}', '[]'::jsonb)::text) <= 131072
           THEN jsonb_set(jsonb_set(doc, '{alliances}', '[]'::jsonb), '{alliances_omitted}', 'true'::jsonb)
         WHEN octet_length(jsonb_set(doc, '{golden_tasks}', '[]'::jsonb)::text) <= 131072
           THEN jsonb_set(jsonb_set(doc, '{golden_tasks}', '[]'::jsonb),
                          '{golden_tasks_omitted}', 'true'::jsonb)
         WHEN octet_length(jsonb_set(jsonb_set(doc, '{alliances}', '[]'::jsonb),
                                    '{golden_tasks}', '[]'::jsonb)::text) <= 131072
           THEN jsonb_set(jsonb_set(jsonb_set(doc, '{alliances}', '[]'::jsonb),
                                    '{golden_tasks}', '[]'::jsonb),
                          '{golden_tasks_omitted}', 'true'::jsonb) || jsonb_build_object('alliances_omitted',true)
         ELSE jsonb_build_object('source','identities','snapshot_at','',
                                 'alliance','NWG','server',1512,'players','[]'::jsonb,
                                 'golden_tasks','[]'::jsonb,'golden_tasks_omitted',true,
                                 'alliance_catalog_version',2,'alliances_omitted',true,
                                 'alliances_total',(SELECT total FROM c_output),'alliances','[]'::jsonb)
       END FROM output;
$function$;

REVOKE ALL ON FUNCTION lw_ds_private.nwg_alliance_snapshot()
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION lw_ds_private.nwg_alliance_snapshot()
  TO lw_ds_streamlit_reader;
COMMIT;

-- Validate in SQL Editor without revealing UIDs:
-- SELECT jsonb_array_length(lw_ds_private.nwg_alliance_snapshot()->'players') AS jogadores,
--        lw_ds_private.nwg_alliance_snapshot()->>'source' AS origem;

-- One evaluation: WITH d AS (SELECT lw_ds_private.nwg_alliance_snapshot() AS v)
-- SELECT jsonb_array_length(v->'players'), jsonb_array_length(v->'alliances') FROM d;
