-- KrishiAI Supabase PostgreSQL Production Hardening, RLS, Storage, Triggers & Vector RPC
-- Synced with live production migrations (002_rls_and_auth_user_id + 003_senior_db_hardening).
-- Safe and idempotent to run in Supabase SQL Editor.

-- 1. Extensions in dedicated schema
CREATE SCHEMA IF NOT EXISTS extensions;
CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions;

CREATE SCHEMA IF NOT EXISTS private;
REVOKE ALL ON SCHEMA private FROM PUBLIC, anon, authenticated;
GRANT USAGE ON SCHEMA private TO service_role;

-- 2. Auth-linked user_id columns, indexes, and nullable password_hash for Supabase Auth users
ALTER TABLE public.users ALTER COLUMN password_hash DROP NOT NULL;

ALTER TABLE public.users ADD COLUMN IF NOT EXISTS auth_user_id UUID;
ALTER TABLE public.users DROP CONSTRAINT IF EXISTS users_auth_user_id_key;
ALTER TABLE public.users ADD CONSTRAINT users_auth_user_id_key UNIQUE (auth_user_id);

ALTER TABLE public.farmer_profiles ADD COLUMN IF NOT EXISTS auth_user_id UUID;
ALTER TABLE public.farmer_profiles DROP CONSTRAINT IF EXISTS farmer_profiles_auth_user_id_key;
ALTER TABLE public.farmer_profiles ADD CONSTRAINT farmer_profiles_auth_user_id_key UNIQUE (auth_user_id);

-- Drop redundant non-unique indexes on columns already backed by UNIQUE indexes
DROP INDEX IF EXISTS public.ix_users_auth_user_id;
DROP INDEX IF EXISTS public.ix_farmer_profiles_auth_user_id;

ALTER TABLE public.farms ADD COLUMN IF NOT EXISTS auth_user_id UUID;
CREATE INDEX IF NOT EXISTS ix_farms_auth_user_id ON public.farms (auth_user_id);

ALTER TABLE public.crops ADD COLUMN IF NOT EXISTS auth_user_id UUID;
CREATE INDEX IF NOT EXISTS ix_crops_auth_user_id ON public.crops (auth_user_id);

ALTER TABLE public.conversations ADD COLUMN IF NOT EXISTS auth_user_id UUID;
CREATE INDEX IF NOT EXISTS ix_conversations_auth_user_id ON public.conversations (auth_user_id);

ALTER TABLE public.messages ADD COLUMN IF NOT EXISTS auth_user_id UUID;
CREATE INDEX IF NOT EXISTS ix_messages_auth_user_id ON public.messages (auth_user_id);

ALTER TABLE public.disease_analyses ADD COLUMN IF NOT EXISTS auth_user_id UUID;
CREATE INDEX IF NOT EXISTS ix_disease_analyses_auth_user_id ON public.disease_analyses (auth_user_id);

ALTER TABLE public.crop_recommendations ADD COLUMN IF NOT EXISTS auth_user_id UUID;
CREATE INDEX IF NOT EXISTS ix_crop_recommendations_auth_user_id ON public.crop_recommendations (auth_user_id);

ALTER TABLE public.soil_records ADD COLUMN IF NOT EXISTS auth_user_id UUID;
CREATE INDEX IF NOT EXISTS ix_soil_records_auth_user_id ON public.soil_records (auth_user_id);

ALTER TABLE public.weather_records ADD COLUMN IF NOT EXISTS auth_user_id UUID;
CREATE INDEX IF NOT EXISTS ix_weather_records_auth_user_id ON public.weather_records (auth_user_id);

ALTER TABLE public.farming_alerts ADD COLUMN IF NOT EXISTS auth_user_id UUID;
CREATE INDEX IF NOT EXISTS ix_farming_alerts_auth_user_id ON public.farming_alerts (auth_user_id);

ALTER TABLE public.farming_activities ADD COLUMN IF NOT EXISTS auth_user_id UUID;
CREATE INDEX IF NOT EXISTS ix_farming_activities_auth_user_id ON public.farming_activities (auth_user_id);

-- Signed Supabase Storage URLs regularly exceed 255 characters
ALTER TABLE public.messages ALTER COLUMN image_path TYPE TEXT;
ALTER TABLE public.disease_analyses ALTER COLUMN image_url TYPE TEXT;

-- Backfill auth_user_id from existing Supabase Auth users if matching email exists
UPDATE public.users u
SET auth_user_id = au.id,
    password_hash = NULL
FROM auth.users au
WHERE lower(u.email) = lower(au.email)
  AND u.auth_user_id IS NULL
  AND (au.email_confirmed_at IS NOT NULL OR au.confirmed_at IS NOT NULL);

UPDATE public.farmer_profiles fp SET auth_user_id = u.auth_user_id
FROM public.users u WHERE fp.user_id = u.id AND fp.auth_user_id IS NULL AND u.auth_user_id IS NOT NULL;

UPDATE public.farms f SET auth_user_id = u.auth_user_id
FROM public.users u WHERE f.user_id = u.id AND f.auth_user_id IS NULL AND u.auth_user_id IS NOT NULL;

UPDATE public.crops c SET auth_user_id = u.auth_user_id
FROM public.users u WHERE c.user_id = u.id AND c.auth_user_id IS NULL AND u.auth_user_id IS NOT NULL;

UPDATE public.conversations cv SET auth_user_id = u.auth_user_id
FROM public.users u WHERE cv.user_id = u.id AND cv.auth_user_id IS NULL AND u.auth_user_id IS NOT NULL;

UPDATE public.messages m SET auth_user_id = cv.auth_user_id
FROM public.conversations cv WHERE m.conversation_id = cv.id AND m.auth_user_id IS NULL AND cv.auth_user_id IS NOT NULL;

UPDATE public.disease_analyses da SET auth_user_id = u.auth_user_id
FROM public.users u WHERE da.user_id = u.id AND da.auth_user_id IS NULL AND u.auth_user_id IS NOT NULL;

UPDATE public.crop_recommendations cr SET auth_user_id = u.auth_user_id
FROM public.users u WHERE cr.user_id = u.id AND cr.auth_user_id IS NULL AND u.auth_user_id IS NOT NULL;

UPDATE public.soil_records sr SET auth_user_id = u.auth_user_id
FROM public.users u WHERE sr.user_id = u.id AND sr.auth_user_id IS NULL AND u.auth_user_id IS NOT NULL;

UPDATE public.weather_records wr SET auth_user_id = u.auth_user_id
FROM public.users u WHERE wr.user_id = u.id AND wr.auth_user_id IS NULL AND u.auth_user_id IS NOT NULL;

UPDATE public.farming_alerts fa SET auth_user_id = u.auth_user_id
FROM public.users u WHERE fa.user_id = u.id AND fa.auth_user_id IS NULL AND u.auth_user_id IS NOT NULL;

UPDATE public.farming_activities act SET auth_user_id = u.auth_user_id
FROM public.users u WHERE act.user_id = u.id AND act.auth_user_id IS NULL AND u.auth_user_id IS NOT NULL;

-- 3. Composite & partial performance indexes + deduplicated market price key
DELETE FROM public.market_prices mp
USING public.market_prices dup
WHERE mp.id > dup.id
  AND mp.commodity = dup.commodity
  AND mp.market = dup.market
  AND mp.district = dup.district
  AND mp.state = dup.state
  AND mp.price_date = dup.price_date
  AND mp.source = dup.source;

CREATE INDEX IF NOT EXISTS ix_conversations_auth_updated ON public.conversations (auth_user_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS ix_crop_recommendations_auth_created ON public.crop_recommendations (auth_user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_disease_analyses_auth_created ON public.disease_analyses (auth_user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_farming_activities_auth_date ON public.farming_activities (auth_user_id, activity_date DESC, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_farming_alerts_auth_verified_read ON public.farming_alerts (auth_user_id, is_read, created_at DESC) WHERE verified = true;
CREATE INDEX IF NOT EXISTS ix_messages_conv_created ON public.messages (conversation_id, created_at);
CREATE INDEX IF NOT EXISTS ix_password_reset_tokens_active ON public.password_reset_tokens (user_id, expires_at) WHERE used_at IS NULL;
CREATE INDEX IF NOT EXISTS ix_revoked_tokens_expires ON public.revoked_tokens (expires_at);
CREATE INDEX IF NOT EXISTS ix_soil_records_auth_created ON public.soil_records (auth_user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_weather_records_auth_fetched ON public.weather_records (auth_user_id, fetched_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS uq_market_prices_entry ON public.market_prices (commodity, market, district, state, price_date, source);

-- 4. Domain CHECK constraints
DO $$
DECLARE
  v_stmt text;
  v_checks text[][] := ARRAY[
    ['users', 'users_email_normalized_check', 'email = lower(btrim(email)) AND length(email) >= 5'],
    ['users', 'users_preferred_language_check', $$preferred_language IN ('en','hi','ml','ta','te','kn','mr','bn','pa','gu')$$],
    ['users', 'users_supabase_no_local_password_check', 'auth_user_id IS NULL OR password_hash IS NULL'],
    ['users', 'users_token_version_check', 'token_version >= 1'],
    ['farmer_profiles', 'farmer_profiles_farm_size_acres_check', 'farm_size_acres > 0'],
    ['farmer_profiles', 'farmer_profiles_farm_size_max_check', 'farm_size_acres <= 10000'],
    ['farmer_profiles', 'farmer_profiles_main_crops_array_check', $$jsonb_typeof(main_crops) = 'array'$$],
    ['farmer_profiles', 'farmer_profiles_preferred_language_check', $$preferred_language IN ('en','hi','ml','ta','te','kn','mr','bn','pa','gu')$$],
    ['farms', 'farms_area_acres_check', 'area_acres > 0'],
    ['farms', 'farms_area_max_check', 'area_acres <= 10000'],
    ['farms', 'farms_latitude_check', 'latitude IS NULL OR (latitude >= -90 AND latitude <= 90)'],
    ['farms', 'farms_longitude_check', 'longitude IS NULL OR (longitude >= -180 AND longitude <= 180)'],
    ['farms', 'farms_soil_ph_check', 'soil_ph IS NULL OR (soil_ph >= 3.0 AND soil_ph <= 10.5)'],
    ['crops', 'crops_growth_stage_check', $$growth_stage IN ('seedling','vegetative','flowering','fruiting','ripening','harvest','dormant')$$],
    ['crops', 'crops_season_check', $$season IN ('Kharif','Rabi','Zaid','Perennial','Whole Year','All')$$],
    ['crops', 'crops_status_check', $$status IN ('active','harvested','failed','planned','archived')$$],
    ['conversations', 'conversations_language_check', $$language IN ('en','hi','ml','ta','te','kn','mr','bn','pa','gu')$$],
    ['messages', 'messages_language_check', $$language IN ('en','hi','ml','ta','te','kn','mr','bn','pa','gu')$$],
    ['messages', 'messages_role_check', $$role IN ('user','assistant')$$],
    ['disease_analyses', 'disease_analyses_confidence_level_check', $$confidence_level IN ('low','medium','high')$$],
    ['disease_analyses', 'disease_analyses_confidence_score_check', 'confidence_score >= 0 AND confidence_score <= 1'],
    ['soil_records', 'soil_records_nitrogen_kg_ha_check', 'nitrogen_kg_ha IS NULL OR nitrogen_kg_ha >= 0'],
    ['soil_records', 'soil_records_phosphorus_kg_ha_check', 'phosphorus_kg_ha IS NULL OR phosphorus_kg_ha >= 0'],
    ['soil_records', 'soil_records_potassium_kg_ha_check', 'potassium_kg_ha IS NULL OR potassium_kg_ha >= 0'],
    ['soil_records', 'soil_records_organic_carbon_pct_check', 'organic_carbon_pct IS NULL OR organic_carbon_pct >= 0'],
    ['soil_records', 'soil_records_soil_ph_check', 'soil_ph IS NULL OR (soil_ph >= 3.0 AND soil_ph <= 10.5)'],
    ['weather_records', 'weather_records_coords_metrics_check', 'latitude >= -90 AND latitude <= 90 AND longitude >= -180 AND longitude <= 180 AND humidity_pct >= 0 AND humidity_pct <= 100 AND rain_probability_pct >= 0 AND rain_probability_pct <= 100 AND precipitation_mm >= 0 AND wind_speed_kmh >= 0'],
    ['market_prices', 'market_prices_bounds_check', 'min_price >= 0 AND max_price >= min_price AND modal_price >= 0'],
    ['farming_alerts', 'farming_alerts_alert_type_check', $$alert_type IN ('weather','crop_reminder','soil','pest','market','system')$$],
    ['farming_alerts', 'farming_alerts_severity_check', $$severity IN ('info','warning','high','critical')$$],
    ['farming_activities', 'farming_activities_status_check', $$status IN ('planned','in_progress','completed','skipped')$$]
  ];
  i int;
BEGIN
  FOR i IN 1..array_length(v_checks, 1) LOOP
    IF NOT EXISTS (
      SELECT 1 FROM pg_constraint con
      JOIN pg_class c ON c.oid = con.conrelid
      JOIN pg_namespace n ON n.oid = c.relnamespace
      WHERE n.nspname = 'public' AND c.relname = v_checks[i][1] AND con.conname = v_checks[i][2]
    ) THEN
      v_stmt := format('ALTER TABLE public.%I ADD CONSTRAINT %I CHECK (%s)', v_checks[i][1], v_checks[i][2], v_checks[i][3]);
      EXECUTE v_stmt;
    END IF;
  END LOOP;
END $$;

-- 5. Enable Row Level Security on every public table (including alembic_version)
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.farmer_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.farms ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.crops ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.disease_analyses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.weather_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.farming_alerts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.crop_recommendations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.soil_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.market_prices ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.farming_activities ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.knowledge_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.password_reset_tokens ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.revoked_tokens ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.alembic_version ENABLE ROW LEVEL SECURITY;

-- 6. Clear old policies so script is idempotent
DROP POLICY IF EXISTS knowledge_chunks_public_read ON public.knowledge_chunks;
DROP POLICY IF EXISTS market_prices_public_read ON public.market_prices;

DO $$
DECLARE
  pol record;
BEGIN
  FOR pol IN
    SELECT schemaname, tablename, policyname
    FROM pg_policies
    WHERE schemaname = 'public'
      AND tablename IN (
        'users', 'farmer_profiles', 'farms', 'crops', 'conversations', 'messages',
        'disease_analyses', 'weather_records', 'farming_alerts', 'crop_recommendations',
        'soil_records', 'market_prices', 'farming_activities', 'knowledge_chunks',
        'password_reset_tokens', 'revoked_tokens', 'alembic_version'
      )
  LOOP
    EXECUTE format('DROP POLICY IF EXISTS %I ON %I.%I', pol.policyname, pol.schemaname, pol.tablename);
  END LOOP;
END $$;

-- 7. Strict RLS Policies: authenticated owner access + verified child FK ownership
CREATE POLICY users_owner_select ON public.users FOR SELECT TO authenticated USING (auth_user_id = (SELECT auth.uid()));
CREATE POLICY users_owner_insert ON public.users FOR INSERT TO authenticated WITH CHECK (auth_user_id = (SELECT auth.uid()));
CREATE POLICY users_owner_update ON public.users FOR UPDATE TO authenticated USING (auth_user_id = (SELECT auth.uid())) WITH CHECK (auth_user_id = (SELECT auth.uid()));
CREATE POLICY users_owner_delete ON public.users FOR DELETE TO authenticated USING (auth_user_id = (SELECT auth.uid()));

CREATE POLICY farmer_profiles_owner_select ON public.farmer_profiles FOR SELECT TO authenticated USING (auth_user_id = (SELECT auth.uid()));
CREATE POLICY farmer_profiles_owner_insert ON public.farmer_profiles FOR INSERT TO authenticated
  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = farmer_profiles.user_id AND u.auth_user_id = (SELECT auth.uid())));
CREATE POLICY farmer_profiles_owner_update ON public.farmer_profiles FOR UPDATE TO authenticated
  USING (auth_user_id = (SELECT auth.uid()))
  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = farmer_profiles.user_id AND u.auth_user_id = (SELECT auth.uid())));
CREATE POLICY farmer_profiles_owner_delete ON public.farmer_profiles FOR DELETE TO authenticated USING (auth_user_id = (SELECT auth.uid()));

CREATE POLICY farms_owner_select ON public.farms FOR SELECT TO authenticated USING (auth_user_id = (SELECT auth.uid()));
CREATE POLICY farms_owner_insert ON public.farms FOR INSERT TO authenticated
  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = farms.user_id AND u.auth_user_id = (SELECT auth.uid())));
CREATE POLICY farms_owner_update ON public.farms FOR UPDATE TO authenticated
  USING (auth_user_id = (SELECT auth.uid()))
  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = farms.user_id AND u.auth_user_id = (SELECT auth.uid())));
CREATE POLICY farms_owner_delete ON public.farms FOR DELETE TO authenticated USING (auth_user_id = (SELECT auth.uid()));

CREATE POLICY crops_owner_select ON public.crops FOR SELECT TO authenticated USING (auth_user_id = (SELECT auth.uid()));
CREATE POLICY crops_owner_insert ON public.crops FOR INSERT TO authenticated
  WITH CHECK (
    auth_user_id = (SELECT auth.uid())
    AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = crops.user_id AND u.auth_user_id = (SELECT auth.uid()))
    AND EXISTS (SELECT 1 FROM public.farms f WHERE f.id = crops.farm_id AND f.auth_user_id = (SELECT auth.uid()))
  );
CREATE POLICY crops_owner_update ON public.crops FOR UPDATE TO authenticated
  USING (auth_user_id = (SELECT auth.uid()))
  WITH CHECK (
    auth_user_id = (SELECT auth.uid())
    AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = crops.user_id AND u.auth_user_id = (SELECT auth.uid()))
    AND EXISTS (SELECT 1 FROM public.farms f WHERE f.id = crops.farm_id AND f.auth_user_id = (SELECT auth.uid()))
  );
CREATE POLICY crops_owner_delete ON public.crops FOR DELETE TO authenticated USING (auth_user_id = (SELECT auth.uid()));

CREATE POLICY conversations_owner_select ON public.conversations FOR SELECT TO authenticated USING (auth_user_id = (SELECT auth.uid()));
CREATE POLICY conversations_owner_insert ON public.conversations FOR INSERT TO authenticated
  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = conversations.user_id AND u.auth_user_id = (SELECT auth.uid())));
CREATE POLICY conversations_owner_update ON public.conversations FOR UPDATE TO authenticated
  USING (auth_user_id = (SELECT auth.uid()))
  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = conversations.user_id AND u.auth_user_id = (SELECT auth.uid())));
CREATE POLICY conversations_owner_delete ON public.conversations FOR DELETE TO authenticated USING (auth_user_id = (SELECT auth.uid()));

CREATE POLICY disease_analyses_owner_select ON public.disease_analyses FOR SELECT TO authenticated USING (auth_user_id = (SELECT auth.uid()));
CREATE POLICY disease_analyses_owner_insert ON public.disease_analyses FOR INSERT TO authenticated
  WITH CHECK (
    auth_user_id = (SELECT auth.uid())
    AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = disease_analyses.user_id AND u.auth_user_id = (SELECT auth.uid()))
    AND (farm_id IS NULL OR EXISTS (SELECT 1 FROM public.farms f WHERE f.id = disease_analyses.farm_id AND f.auth_user_id = (SELECT auth.uid())))
  );
CREATE POLICY disease_analyses_owner_update ON public.disease_analyses FOR UPDATE TO authenticated
  USING (auth_user_id = (SELECT auth.uid()))
  WITH CHECK (
    auth_user_id = (SELECT auth.uid())
    AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = disease_analyses.user_id AND u.auth_user_id = (SELECT auth.uid()))
    AND (farm_id IS NULL OR EXISTS (SELECT 1 FROM public.farms f WHERE f.id = disease_analyses.farm_id AND f.auth_user_id = (SELECT auth.uid())))
  );
CREATE POLICY disease_analyses_owner_delete ON public.disease_analyses FOR DELETE TO authenticated USING (auth_user_id = (SELECT auth.uid()));

CREATE POLICY crop_recommendations_owner_select ON public.crop_recommendations FOR SELECT TO authenticated USING (auth_user_id = (SELECT auth.uid()));
CREATE POLICY crop_recommendations_owner_insert ON public.crop_recommendations FOR INSERT TO authenticated
  WITH CHECK (
    auth_user_id = (SELECT auth.uid())
    AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = crop_recommendations.user_id AND u.auth_user_id = (SELECT auth.uid()))
    AND (farm_id IS NULL OR EXISTS (SELECT 1 FROM public.farms f WHERE f.id = crop_recommendations.farm_id AND f.auth_user_id = (SELECT auth.uid())))
  );
CREATE POLICY crop_recommendations_owner_update ON public.crop_recommendations FOR UPDATE TO authenticated
  USING (auth_user_id = (SELECT auth.uid()))
  WITH CHECK (
    auth_user_id = (SELECT auth.uid())
    AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = crop_recommendations.user_id AND u.auth_user_id = (SELECT auth.uid()))
    AND (farm_id IS NULL OR EXISTS (SELECT 1 FROM public.farms f WHERE f.id = crop_recommendations.farm_id AND f.auth_user_id = (SELECT auth.uid())))
  );
CREATE POLICY crop_recommendations_owner_delete ON public.crop_recommendations FOR DELETE TO authenticated USING (auth_user_id = (SELECT auth.uid()));

CREATE POLICY soil_records_owner_select ON public.soil_records FOR SELECT TO authenticated USING (auth_user_id = (SELECT auth.uid()));
CREATE POLICY soil_records_owner_insert ON public.soil_records FOR INSERT TO authenticated
  WITH CHECK (
    auth_user_id = (SELECT auth.uid())
    AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = soil_records.user_id AND u.auth_user_id = (SELECT auth.uid()))
    AND (farm_id IS NULL OR EXISTS (SELECT 1 FROM public.farms f WHERE f.id = soil_records.farm_id AND f.auth_user_id = (SELECT auth.uid())))
  );
CREATE POLICY soil_records_owner_update ON public.soil_records FOR UPDATE TO authenticated
  USING (auth_user_id = (SELECT auth.uid()))
  WITH CHECK (
    auth_user_id = (SELECT auth.uid())
    AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = soil_records.user_id AND u.auth_user_id = (SELECT auth.uid()))
    AND (farm_id IS NULL OR EXISTS (SELECT 1 FROM public.farms f WHERE f.id = soil_records.farm_id AND f.auth_user_id = (SELECT auth.uid())))
  );
CREATE POLICY soil_records_owner_delete ON public.soil_records FOR DELETE TO authenticated USING (auth_user_id = (SELECT auth.uid()));

CREATE POLICY weather_records_owner_select ON public.weather_records FOR SELECT TO authenticated USING (auth_user_id = (SELECT auth.uid()));
CREATE POLICY weather_records_owner_insert ON public.weather_records FOR INSERT TO authenticated
  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = weather_records.user_id AND u.auth_user_id = (SELECT auth.uid())));
CREATE POLICY weather_records_owner_update ON public.weather_records FOR UPDATE TO authenticated
  USING (auth_user_id = (SELECT auth.uid()))
  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = weather_records.user_id AND u.auth_user_id = (SELECT auth.uid())));
CREATE POLICY weather_records_owner_delete ON public.weather_records FOR DELETE TO authenticated USING (auth_user_id = (SELECT auth.uid()));

CREATE POLICY farming_alerts_owner_select ON public.farming_alerts FOR SELECT TO authenticated USING (auth_user_id = (SELECT auth.uid()));
CREATE POLICY farming_alerts_owner_insert ON public.farming_alerts FOR INSERT TO authenticated
  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = farming_alerts.user_id AND u.auth_user_id = (SELECT auth.uid())));
CREATE POLICY farming_alerts_owner_update ON public.farming_alerts FOR UPDATE TO authenticated
  USING (auth_user_id = (SELECT auth.uid()))
  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = farming_alerts.user_id AND u.auth_user_id = (SELECT auth.uid())));
CREATE POLICY farming_alerts_owner_delete ON public.farming_alerts FOR DELETE TO authenticated USING (auth_user_id = (SELECT auth.uid()));

CREATE POLICY farming_activities_owner_select ON public.farming_activities FOR SELECT TO authenticated USING (auth_user_id = (SELECT auth.uid()));
CREATE POLICY farming_activities_owner_insert ON public.farming_activities FOR INSERT TO authenticated
  WITH CHECK (
    auth_user_id = (SELECT auth.uid())
    AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = farming_activities.user_id AND u.auth_user_id = (SELECT auth.uid()))
    AND (farm_id IS NULL OR EXISTS (SELECT 1 FROM public.farms f WHERE f.id = farming_activities.farm_id AND f.auth_user_id = (SELECT auth.uid())))
    AND (crop_id IS NULL OR EXISTS (SELECT 1 FROM public.crops c WHERE c.id = farming_activities.crop_id AND c.auth_user_id = (SELECT auth.uid())))
  );
CREATE POLICY farming_activities_owner_update ON public.farming_activities FOR UPDATE TO authenticated
  USING (auth_user_id = (SELECT auth.uid()))
  WITH CHECK (
    auth_user_id = (SELECT auth.uid())
    AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = farming_activities.user_id AND u.auth_user_id = (SELECT auth.uid()))
    AND (farm_id IS NULL OR EXISTS (SELECT 1 FROM public.farms f WHERE f.id = farming_activities.farm_id AND f.auth_user_id = (SELECT auth.uid())))
    AND (crop_id IS NULL OR EXISTS (SELECT 1 FROM public.crops c WHERE c.id = farming_activities.crop_id AND c.auth_user_id = (SELECT auth.uid())))
  );
CREATE POLICY farming_activities_owner_delete ON public.farming_activities FOR DELETE TO authenticated USING (auth_user_id = (SELECT auth.uid()));

CREATE POLICY messages_owner_select ON public.messages FOR SELECT TO authenticated
  USING (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.conversations c WHERE c.id = messages.conversation_id AND c.auth_user_id = (SELECT auth.uid())));
CREATE POLICY messages_owner_insert ON public.messages FOR INSERT TO authenticated
  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.conversations c WHERE c.id = messages.conversation_id AND c.auth_user_id = (SELECT auth.uid())));
CREATE POLICY messages_owner_update ON public.messages FOR UPDATE TO authenticated
  USING (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.conversations c WHERE c.id = messages.conversation_id AND c.auth_user_id = (SELECT auth.uid())))
  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.conversations c WHERE c.id = messages.conversation_id AND c.auth_user_id = (SELECT auth.uid())));
CREATE POLICY messages_owner_delete ON public.messages FOR DELETE TO authenticated
  USING (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.conversations c WHERE c.id = messages.conversation_id AND c.auth_user_id = (SELECT auth.uid())));

-- Reference tables: authenticated read-only
CREATE POLICY knowledge_chunks_auth_read ON public.knowledge_chunks FOR SELECT TO authenticated USING (true);
CREATE POLICY market_prices_auth_read ON public.market_prices FOR SELECT TO authenticated USING (true);

-- Explicit deny-all policies on internal security/migration tables
CREATE POLICY "Deny direct API access to password reset tokens" ON public.password_reset_tokens FOR ALL TO anon, authenticated USING (false) WITH CHECK (false);
CREATE POLICY "Deny direct API access to revoked tokens" ON public.revoked_tokens FOR ALL TO anon, authenticated USING (false) WITH CHECK (false);
CREATE POLICY "Deny direct API access to alembic_version" ON public.alembic_version FOR ALL TO anon, authenticated USING (false) WITH CHECK (false);

-- 8. Least-privilege table, sequence, and routine grants
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC, anon, authenticated;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC, anon, authenticated;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC, anon, authenticated;

GRANT USAGE ON SCHEMA public TO anon, authenticated, service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO service_role;
GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO service_role;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO service_role;

ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM PUBLIC, anon, authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON SEQUENCES FROM PUBLIC, anon, authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON FUNCTIONS FROM PUBLIC, anon, authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT EXECUTE ON FUNCTIONS TO service_role;

GRANT SELECT ON public.knowledge_chunks TO authenticated;
GRANT SELECT ON public.market_prices TO authenticated;

GRANT SELECT ON public.users TO authenticated;
GRANT UPDATE (name, state, district, preferred_language, is_onboarded) ON public.users TO authenticated;

GRANT SELECT, INSERT, UPDATE, DELETE ON public.farmer_profiles TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.farms TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.crops TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.conversations TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.messages TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.disease_analyses TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.crop_recommendations TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.soil_records TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.weather_records TO authenticated;
GRANT SELECT, UPDATE (is_read), DELETE ON public.farming_alerts TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.farming_activities TO authenticated;

GRANT USAGE, SELECT ON SEQUENCE
  public.farmer_profiles_id_seq,
  public.farms_id_seq,
  public.crops_id_seq,
  public.conversations_id_seq,
  public.messages_id_seq,
  public.disease_analyses_id_seq,
  public.crop_recommendations_id_seq,
  public.soil_records_id_seq,
  public.weather_records_id_seq,
  public.farming_activities_id_seq
TO authenticated;

-- 9. Trigger functions (immutable search_path)
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.handle_new_auth_user()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
  v_user_id bigint;
  v_name text;
  v_state text;
  v_district text;
  v_lang text;
  v_email text;
BEGIN
  v_email := COALESCE(NULLIF(lower(btrim(NEW.email)), ''), NEW.id::text || '@auth.invalid');
  v_name := left(
    COALESCE(
      NULLIF(btrim(NEW.raw_user_meta_data ->> 'name'), ''),
      NULLIF(btrim(NEW.raw_user_meta_data ->> 'full_name'), ''),
      split_part(v_email, '@', 1)
    ),
    120
  );
  v_state := left(COALESCE(NULLIF(btrim(NEW.raw_user_meta_data ->> 'state'), ''), 'Kerala'), 100);
  v_district := left(COALESCE(NULLIF(btrim(NEW.raw_user_meta_data ->> 'district'), ''), 'Wayanad'), 100);
  v_lang := lower(btrim(COALESCE(NEW.raw_user_meta_data ->> 'preferred_language', 'en')));
  IF v_lang NOT IN ('en', 'hi', 'ml', 'ta', 'te', 'kn', 'mr', 'bn', 'pa', 'gu') THEN
    v_lang := 'en';
  END IF;

  -- Only link an existing unlinked local row when the auth email is verified
  IF NEW.email_confirmed_at IS NOT NULL OR NEW.confirmed_at IS NOT NULL THEN
    UPDATE public.users
    SET auth_user_id = NEW.id,
        password_hash = NULL,
        token_version = token_version + 1,
        updated_at = now()
    WHERE email = v_email
      AND auth_user_id IS NULL
    RETURNING id INTO v_user_id;
  END IF;

  IF v_user_id IS NULL THEN
    INSERT INTO public.users (auth_user_id, name, email, password_hash, state, district, preferred_language, is_onboarded)
    VALUES (NEW.id, v_name, v_email, NULL, v_state, v_district, v_lang, false)
    ON CONFLICT (auth_user_id) DO NOTHING
    RETURNING id INTO v_user_id;

    IF v_user_id IS NOT NULL THEN
      INSERT INTO public.farming_alerts (user_id, auth_user_id, alert_type, severity, title, message, source, verified)
      VALUES (
        v_user_id,
        NEW.id,
        'crop_reminder',
        'info',
        'Complete Your Farm Profile',
        'Add your soil type, farm size, and crops in Onboarding so KrishiAI can personalize weather and crop guidance.',
        'KrishiAI System Advisory',
        true
      );
    END IF;
  END IF;

  RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.handle_auth_user_updated()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
  v_email text;
  v_linked_id bigint;
BEGIN
  v_email := COALESCE(NULLIF(lower(btrim(NEW.email)), ''), NEW.id::text || '@auth.invalid');

  IF NEW.email IS DISTINCT FROM OLD.email THEN
    UPDATE public.users
    SET email = v_email,
        updated_at = now()
    WHERE auth_user_id = NEW.id;
  END IF;

  IF (OLD.email_confirmed_at IS NULL AND NEW.email_confirmed_at IS NOT NULL)
     OR (OLD.confirmed_at IS NULL AND NEW.confirmed_at IS NOT NULL) THEN
    IF NOT EXISTS (SELECT 1 FROM public.users WHERE auth_user_id = NEW.id) THEN
      UPDATE public.users
      SET auth_user_id = NEW.id,
          password_hash = NULL,
          token_version = token_version + 1,
          updated_at = now()
      WHERE email = v_email
        AND auth_user_id IS NULL
      RETURNING id INTO v_linked_id;
    END IF;
  END IF;

  RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.sync_user_scoped_ids()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
DECLARE
  v_caller_uid uuid := (SELECT auth.uid());
  v_resolved_user_id bigint;
BEGIN
  IF TG_OP = 'UPDATE' THEN
    IF NEW.auth_user_id IS DISTINCT FROM OLD.auth_user_id THEN
      RAISE EXCEPTION 'auth_user_id cannot be reassigned' USING ERRCODE = '42501';
    END IF;
    IF NEW.user_id IS DISTINCT FROM OLD.user_id THEN
      RAISE EXCEPTION 'user_id cannot be reassigned' USING ERRCODE = '42501';
    END IF;
    RETURN NEW;
  END IF;

  IF NEW.auth_user_id IS NULL AND v_caller_uid IS NOT NULL THEN
    NEW.auth_user_id := v_caller_uid;
  END IF;

  IF NEW.auth_user_id IS NOT NULL THEN
    SELECT u.id INTO v_resolved_user_id
    FROM public.users u
    WHERE u.auth_user_id = NEW.auth_user_id;

    IF v_resolved_user_id IS NULL THEN
      RAISE EXCEPTION 'No matching public.users record for auth_user_id %', NEW.auth_user_id
        USING ERRCODE = '23503';
    END IF;

    IF NEW.user_id IS NULL THEN
      NEW.user_id := v_resolved_user_id;
    ELSIF NEW.user_id <> v_resolved_user_id THEN
      RAISE EXCEPTION 'user_id does not match auth_user_id owner'
        USING ERRCODE = '42501';
    END IF;
  END IF;

  RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.sync_message_owner_ids()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
DECLARE
  v_conv_auth_uid uuid;
BEGIN
  IF TG_OP = 'UPDATE' THEN
    IF NEW.conversation_id IS DISTINCT FROM OLD.conversation_id THEN
      RAISE EXCEPTION 'conversation_id cannot be reassigned' USING ERRCODE = '42501';
    END IF;
    IF NEW.auth_user_id IS DISTINCT FROM OLD.auth_user_id THEN
      RAISE EXCEPTION 'auth_user_id cannot be reassigned' USING ERRCODE = '42501';
    END IF;
    RETURN NEW;
  END IF;

  SELECT c.auth_user_id INTO v_conv_auth_uid
  FROM public.conversations c
  WHERE c.id = NEW.conversation_id;

  IF NEW.auth_user_id IS NULL THEN
    NEW.auth_user_id := COALESCE(v_conv_auth_uid, (SELECT auth.uid()));
  ELSIF v_conv_auth_uid IS NOT NULL AND NEW.auth_user_id <> v_conv_auth_uid THEN
    RAISE EXCEPTION 'Message auth_user_id does not match parent conversation owner'
      USING ERRCODE = '42501';
  END IF;

  RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION private.cleanup_expired_security_artifacts()
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
  v_revoked_deleted bigint := 0;
  v_resets_deleted bigint := 0;
  v_alerts_deleted bigint := 0;
BEGIN
  DELETE FROM public.revoked_tokens WHERE expires_at < now();
  GET DIAGNOSTICS v_revoked_deleted = ROW_COUNT;

  DELETE FROM public.password_reset_tokens
  WHERE expires_at < now() - interval '7 days'
     OR (used_at IS NOT NULL AND used_at < now() - interval '7 days');
  GET DIAGNOSTICS v_resets_deleted = ROW_COUNT;

  DELETE FROM public.farming_alerts
  WHERE expires_at IS NOT NULL
    AND expires_at < now() - interval '14 days';
  GET DIAGNOSTICS v_alerts_deleted = ROW_COUNT;

  RETURN jsonb_build_object(
    'revoked_tokens_deleted', v_revoked_deleted,
    'password_reset_tokens_deleted', v_resets_deleted,
    'expired_alerts_deleted', v_alerts_deleted
  );
END;
$$;

REVOKE ALL ON FUNCTION private.cleanup_expired_security_artifacts() FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION private.cleanup_expired_security_artifacts() TO service_role;

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'auth' AND c.relname = 'users' AND t.tgname = 'on_auth_user_created') THEN
    CREATE TRIGGER on_auth_user_created AFTER INSERT ON auth.users FOR EACH ROW EXECUTE FUNCTION public.handle_new_auth_user();
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'auth' AND c.relname = 'users' AND t.tgname = 'on_auth_user_updated') THEN
    CREATE TRIGGER on_auth_user_updated AFTER UPDATE OF email, email_confirmed_at, confirmed_at ON auth.users FOR EACH ROW EXECUTE FUNCTION public.handle_auth_user_updated();
  END IF;
END $$;

DROP TRIGGER IF EXISTS trg_users_updated_at ON public.users;
CREATE TRIGGER trg_users_updated_at BEFORE UPDATE ON public.users FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS trg_farmer_profiles_updated_at ON public.farmer_profiles;
CREATE TRIGGER trg_farmer_profiles_updated_at BEFORE UPDATE ON public.farmer_profiles FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS trg_farms_updated_at ON public.farms;
CREATE TRIGGER trg_farms_updated_at BEFORE UPDATE ON public.farms FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS trg_crops_updated_at ON public.crops;
CREATE TRIGGER trg_crops_updated_at BEFORE UPDATE ON public.crops FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS trg_conversations_updated_at ON public.conversations;
CREATE TRIGGER trg_conversations_updated_at BEFORE UPDATE ON public.conversations FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS trg_farming_activities_updated_at ON public.farming_activities;
CREATE TRIGGER trg_farming_activities_updated_at BEFORE UPDATE ON public.farming_activities FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS trg_farmer_profiles_sync_ids ON public.farmer_profiles;
CREATE TRIGGER trg_farmer_profiles_sync_ids BEFORE INSERT OR UPDATE ON public.farmer_profiles FOR EACH ROW EXECUTE FUNCTION public.sync_user_scoped_ids();

DROP TRIGGER IF EXISTS trg_farms_sync_ids ON public.farms;
CREATE TRIGGER trg_farms_sync_ids BEFORE INSERT OR UPDATE ON public.farms FOR EACH ROW EXECUTE FUNCTION public.sync_user_scoped_ids();

DROP TRIGGER IF EXISTS trg_crops_sync_ids ON public.crops;
CREATE TRIGGER trg_crops_sync_ids BEFORE INSERT OR UPDATE ON public.crops FOR EACH ROW EXECUTE FUNCTION public.sync_user_scoped_ids();

DROP TRIGGER IF EXISTS trg_conversations_sync_ids ON public.conversations;
CREATE TRIGGER trg_conversations_sync_ids BEFORE INSERT OR UPDATE ON public.conversations FOR EACH ROW EXECUTE FUNCTION public.sync_user_scoped_ids();

DROP TRIGGER IF EXISTS trg_disease_analyses_sync_ids ON public.disease_analyses;
CREATE TRIGGER trg_disease_analyses_sync_ids BEFORE INSERT OR UPDATE ON public.disease_analyses FOR EACH ROW EXECUTE FUNCTION public.sync_user_scoped_ids();

DROP TRIGGER IF EXISTS trg_crop_recommendations_sync_ids ON public.crop_recommendations;
CREATE TRIGGER trg_crop_recommendations_sync_ids BEFORE INSERT OR UPDATE ON public.crop_recommendations FOR EACH ROW EXECUTE FUNCTION public.sync_user_scoped_ids();

DROP TRIGGER IF EXISTS trg_soil_records_sync_ids ON public.soil_records;
CREATE TRIGGER trg_soil_records_sync_ids BEFORE INSERT OR UPDATE ON public.soil_records FOR EACH ROW EXECUTE FUNCTION public.sync_user_scoped_ids();

DROP TRIGGER IF EXISTS trg_weather_records_sync_ids ON public.weather_records;
CREATE TRIGGER trg_weather_records_sync_ids BEFORE INSERT OR UPDATE ON public.weather_records FOR EACH ROW EXECUTE FUNCTION public.sync_user_scoped_ids();

DROP TRIGGER IF EXISTS trg_farming_alerts_sync_ids ON public.farming_alerts;
CREATE TRIGGER trg_farming_alerts_sync_ids BEFORE INSERT OR UPDATE ON public.farming_alerts FOR EACH ROW EXECUTE FUNCTION public.sync_user_scoped_ids();

DROP TRIGGER IF EXISTS trg_farming_activities_sync_ids ON public.farming_activities;
CREATE TRIGGER trg_farming_activities_sync_ids BEFORE INSERT OR UPDATE ON public.farming_activities FOR EACH ROW EXECUTE FUNCTION public.sync_user_scoped_ids();

DROP TRIGGER IF EXISTS trg_messages_sync_ids ON public.messages;
CREATE TRIGGER trg_messages_sync_ids BEFORE INSERT OR UPDATE ON public.messages FOR EACH ROW EXECUTE FUNCTION public.sync_message_owner_ids();

-- 10. Private plant-images Storage Bucket & Owner-Folder Policies
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
  'plant-images',
  'plant-images',
  false,
  5242880,
  ARRAY['image/jpeg', 'image/png', 'image/webp']
)
ON CONFLICT (id) DO UPDATE SET
  public = false,
  file_size_limit = 5242880,
  allowed_mime_types = ARRAY['image/jpeg', 'image/png', 'image/webp'];

DROP POLICY IF EXISTS plant_images_select ON storage.objects;
DROP POLICY IF EXISTS plant_images_insert ON storage.objects;
DROP POLICY IF EXISTS plant_images_update ON storage.objects;
DROP POLICY IF EXISTS plant_images_delete ON storage.objects;
DROP POLICY IF EXISTS plant_images_owner_select ON storage.objects;
DROP POLICY IF EXISTS plant_images_owner_insert ON storage.objects;
DROP POLICY IF EXISTS plant_images_owner_update ON storage.objects;
DROP POLICY IF EXISTS plant_images_owner_delete ON storage.objects;

CREATE POLICY plant_images_owner_select ON storage.objects FOR SELECT TO authenticated
  USING (bucket_id = 'plant-images' AND (storage.foldername(name))[1] = ((SELECT auth.uid()))::text);

CREATE POLICY plant_images_owner_insert ON storage.objects FOR INSERT TO authenticated
  WITH CHECK (bucket_id = 'plant-images' AND (storage.foldername(name))[1] = ((SELECT auth.uid()))::text);

CREATE POLICY plant_images_owner_update ON storage.objects FOR UPDATE TO authenticated
  USING (bucket_id = 'plant-images' AND (storage.foldername(name))[1] = ((SELECT auth.uid()))::text)
  WITH CHECK (bucket_id = 'plant-images' AND (storage.foldername(name))[1] = ((SELECT auth.uid()))::text);

CREATE POLICY plant_images_owner_delete ON storage.objects FOR DELETE TO authenticated
  USING (bucket_id = 'plant-images' AND (storage.foldername(name))[1] = ((SELECT auth.uid()))::text);

-- 11. Vector similarity RPC function (pgvector + bounded result limit)
CREATE OR REPLACE FUNCTION public.match_knowledge_chunks(
  query_embedding extensions.vector(384),
  match_count integer DEFAULT 5
)
RETURNS TABLE (
  id bigint,
  slug text,
  title text,
  category text,
  crop text,
  region text,
  source_name text,
  source_url text,
  content text,
  similarity double precision
)
LANGUAGE sql
STABLE
SET search_path = ''
AS $$
  SELECT
    kc.id,
    kc.slug,
    kc.title,
    kc.category,
    kc.crop,
    kc.region,
    kc.source_name,
    kc.source_url,
    kc.content,
    1.0 - (kc.embedding OPERATOR(extensions.<=>) query_embedding)::double precision AS similarity
  FROM public.knowledge_chunks kc
  WHERE kc.embedding IS NOT NULL
  ORDER BY kc.embedding OPERATOR(extensions.<=>) query_embedding
  LIMIT LEAST(GREATEST(match_count, 1), 20);
$$;

GRANT EXECUTE ON FUNCTION public.match_knowledge_chunks(extensions.vector(384), integer) TO authenticated, service_role;

-- Refresh planner statistics after schema & index creation
ANALYZE public.users;
ANALYZE public.farmer_profiles;
ANALYZE public.farms;
ANALYZE public.crops;
ANALYZE public.conversations;
ANALYZE public.messages;
ANALYZE public.disease_analyses;
ANALYZE public.weather_records;
ANALYZE public.farming_alerts;
ANALYZE public.crop_recommendations;
ANALYZE public.soil_records;
ANALYZE public.market_prices;
ANALYZE public.farming_activities;
ANALYZE public.knowledge_chunks;
ANALYZE public.password_reset_tokens;
ANALYZE public.revoked_tokens;
