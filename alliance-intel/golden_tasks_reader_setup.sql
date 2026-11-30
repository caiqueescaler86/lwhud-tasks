-- Independent read-only golden-task snapshot. Run in the existing DS project.
-- No schema reinstall, data deletion, new credentials or quota changes.
BEGIN;
DO $check$
BEGIN
  IF to_regrole('lw_ds_streamlit_reader') IS NULL
     OR to_regclass('public.lw_hud_current_records') IS NULL
     OR to_regprocedure('lw_maintenance.task_cutoff(timestamptz)') IS NULL
     OR to_regnamespace('lw_ds_private') IS NULL THEN
    RAISE EXCEPTION 'Existing LWHUD/DS reader setup is required';
  END IF;
END;
$check$;

CREATE OR REPLACE FUNCTION lw_ds_private.golden_tasks_snapshot()
RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = ''
AS $body$
WITH cycle AS (
  SELECT lw_maintenance.task_cutoff(now()) AS cutoff
), source_rows AS MATERIALIZED (
  SELECT r.id,r.observed_at,r.received_at,r.payload,
    coalesce(nullif(r.payload->>'point_id',''),
      CASE WHEN r.entity_uid LIKE 'task:%:%:%' THEN split_part(r.entity_uid,':',3) END) AS point,
    coalesce(nullif(r.payload->>'cfg_id',''),
      CASE WHEN r.entity_uid LIKE 'task:%:%:%' THEN split_part(r.entity_uid,':',4) END) AS cfg
  FROM public.lw_hud_current_records r CROSS JOIN cycle c
  WHERE r.kind='task' AND r.observed_at>=c.cutoff
    AND r.observed_at<=now()+interval '5 minutes'
    AND CASE WHEN r.payload->>'server_id' ~ '^[0-9]{1,6}$'
             THEN (r.payload->>'server_id')::integer>0
                  AND (r.payload->>'server_id')::integer<>1512
             ELSE false END
), latest AS (
  SELECT DISTINCT ON (payload->>'server_id',point,cfg)
    observed_at,id,payload
  FROM source_rows
  WHERE point ~ '^[0-9]{1,18}$' AND cfg ~ '^[0-9]{1,18}$'
  ORDER BY payload->>'server_id',point,cfg,observed_at DESC,received_at DESC,id DESC
), typed AS (
  SELECT *,
    CASE WHEN payload->>'steals_used' ~ '^[0-9]{1,6}$'
         THEN (payload->>'steals_used')::integer END AS used,
    CASE WHEN payload->>'steals_max' ~ '^([1-9]|1[0-9]|20)$'
         THEN (payload->>'steals_max')::integer ELSE 3 END AS maximum
  FROM latest
), eligible AS MATERIALIZED (
  SELECT * FROM typed
  WHERE payload->>'level' IN ('5','6','7')
    AND payload->>'x' ~ '^[0-9]{1,4}$'
    AND payload->>'y' ~ '^[0-9]{1,4}$'
    AND (used IS NULL OR used<maximum)
), bounded AS (
  SELECT * FROM eligible ORDER BY observed_at DESC,id DESC LIMIT 256
), doc AS (
  SELECT jsonb_build_object(
    'golden_tasks_version',1,
    'golden_task_cycle',(SELECT cutoff::text FROM cycle),
    'generated_at',now()::text,
    'golden_tasks_total',(SELECT count(*) FROM eligible),
    'golden_tasks_truncated',(SELECT count(*)>256 FROM eligible),
    'golden_tasks',coalesce(jsonb_agg(jsonb_build_object(
      'server',payload->>'server_id','level',payload->>'level',
      'x',payload->>'x','y',payload->>'y',
      'steals_used',used,'steals_max',maximum,
      'task_status',left(coalesce(payload->>'task_status','unknown'),64),
      'ready_at_utc',left(coalesce(payload->>'ready_at_utc',''),48),
      'observed_at',observed_at::text
    ) ORDER BY observed_at DESC,id DESC),'[]'::jsonb)
  ) AS data FROM bounded
)
SELECT CASE WHEN octet_length(data::text)<=98304 THEN data
       ELSE jsonb_set(data,'{golden_tasks}','[]'::jsonb) ||
            jsonb_build_object('golden_tasks_omitted',true)
       END FROM doc;
$body$;

-- This private function accepts no caller input and returns no player/task IDs.
-- The dedicated read-only database login, not Supabase Auth, is its caller.
REVOKE ALL ON FUNCTION lw_ds_private.golden_tasks_snapshot()
  FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION lw_ds_private.golden_tasks_snapshot()
  TO lw_ds_streamlit_reader;
COMMIT;

-- Validate once (no IDs or credentials in the result).
WITH s AS (SELECT lw_ds_private.golden_tasks_snapshot() AS d)
SELECT d->>'golden_task_cycle' AS ciclo,
       (d->>'golden_tasks_total')::integer AS total_nuvem,
       jsonb_array_length(d->'golden_tasks') AS retornadas,
       coalesce((d->>'golden_tasks_omitted')::boolean,false) AS limite_bytes,
       d->>'generated_at' AS consulta_utc
FROM s;
