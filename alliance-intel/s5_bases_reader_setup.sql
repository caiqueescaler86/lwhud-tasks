-- Bases S5: install in the existing LWHUD/DS Supabase project.
-- Read-only portal endpoint; reuse current location records, no new writes,
-- jobs, credentials or changes to the existing reader functions.
BEGIN;
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '45s';
DO $check$
BEGIN
  IF to_regrole('lw_ds_streamlit_reader') IS NULL
     OR to_regnamespace('lw_ds_private') IS NULL
     OR to_regclass('public.lw_hud_current_records') IS NULL THEN
    RAISE EXCEPTION 'Existing LWHUD/DS reader setup is required';
  END IF;
END;
$check$;

-- Small partial index; no history backfill. Existing location projection
-- replaces the old payload on a newer observation, including a changed skin.
CREATE INDEX IF NOT EXISTS lw_s5_base_recent_v1_idx
ON public.lw_hud_current_records (observed_at DESC, id DESC)
WHERE kind = 'location' AND source_command = 'world.get.block'
  AND payload->>'s5_skin_id' = '10011'
  AND payload->>'s5_variant_id' = '10007';

CREATE OR REPLACE FUNCTION lw_ds_private.s5_bases_snapshot()
RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = ''
AS $body$
WITH recent AS MATERIALIZED (
  SELECT observed_at, id, payload
  FROM public.lw_hud_current_records
  WHERE kind = 'location' AND source_command = 'world.get.block'
    AND payload->>'s5_skin_id' = '10011'
    AND payload->>'s5_variant_id' = '10007'
    AND observed_at >= now() - interval '24 hours'
    AND observed_at <= now() + interval '5 minutes'
    AND payload->>'s5_home_server' ~ '^[1-9][0-9]{0,5}$'
    AND payload->>'s5_map_server' ~ '^[1-9][0-9]{0,5}$'
    AND payload->>'x' ~ '^[0-9]{1,3}$'
    AND payload->>'y' ~ '^[0-9]{1,4}$'
    AND nullif(btrim(payload->>'name'), '') IS NOT NULL
    AND CASE WHEN payload->>'s5_variant_expires_ms' ~ '^[1-9][0-9]{12}$'
             THEN (payload->>'s5_variant_expires_ms')::bigint > extract(epoch FROM now())*1000
             ELSE false END
  ORDER BY observed_at DESC,id DESC LIMIT 257
), bounded AS (
  SELECT * FROM recent ORDER BY observed_at DESC,id DESC LIMIT 256
), doc AS (
  SELECT jsonb_build_object(
    'version',1,'generated_at',now()::text,
    'truncated',(SELECT count(*)>256 FROM recent),
    'bases',coalesce(jsonb_agg(jsonb_build_object(
      'name',left(payload->>'name',96),
      'alliance',left(coalesce(payload->>'alliance_tag',''),24),
      'home_server',payload->>'s5_home_server',
      'map_server',payload->>'s5_map_server',
      'x',payload->>'x','y',payload->>'y',
      'skin',10011,'variant',10007,
      'expires_ms',payload->>'s5_variant_expires_ms',
      'observed_at',observed_at::text
    ) ORDER BY observed_at DESC,id DESC),'[]'::jsonb)
  ) AS d FROM bounded
)
SELECT CASE WHEN octet_length(d::text)<=98304 THEN d
            ELSE jsonb_set(d,'{bases}','[]'::jsonb)||jsonb_build_object('omitted',true)
       END FROM doc;
$body$;
-- Dedicated DS login; no exposure to anonymous or authenticated API roles.
REVOKE ALL ON FUNCTION lw_ds_private.s5_bases_snapshot()
 FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION lw_ds_private.s5_bases_snapshot() TO lw_ds_streamlit_reader;
COMMIT;

-- Verify the private reader without returning any names or UIDs.
WITH s AS MATERIALIZED (SELECT lw_ds_private.s5_bases_snapshot() AS d)
SELECT jsonb_array_length(d->'bases') AS bases,
       d->>'truncated' AS truncado,
       d->>'generated_at' AS consulta_utc,
       has_function_privilege('lw_ds_streamlit_reader', 'lw_ds_private.s5_bases_snapshot()', 'EXECUTE') AS reader_ok,
       has_function_privilege('anon', 'lw_ds_private.s5_bases_snapshot()', 'EXECUTE') AS anon_access,
       has_function_privilege('authenticated', 'lw_ds_private.s5_bases_snapshot()', 'EXECUTE') AS authenticated_access
FROM s;
