"""Senior database hardening: Supabase least-privilege RLS, storage privacy, triggers, constraints, and indexes.

Revision ID: 003_senior_db_hardening
Revises: 002_rls_and_auth_user_id
Create Date: 2026-04-20 00:00:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "003_senior_db_hardening"
down_revision: Union[str, None] = "002_rls_and_auth_user_id"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ALLOWED_LANGUAGES_SQL = "'en', 'hi', 'ml', 'ta', 'te', 'kn', 'mr', 'bn', 'pa', 'gu'"

USER_ID_SCOPED_TABLES = (
    "farmer_profiles",
    "farms",
    "crops",
    "conversations",
    "disease_analyses",
    "crop_recommendations",
    "soil_records",
    "weather_records",
    "farming_alerts",
    "farming_activities",
)

ALL_COMPOSITE_INDEXES_COMMON = (
    ("ix_conversations_auth_updated", "conversations", "auth_user_id, updated_at DESC"),
    ("ix_crop_recommendations_auth_created", "crop_recommendations", "auth_user_id, created_at DESC"),
    ("ix_disease_analyses_auth_created", "disease_analyses", "auth_user_id, created_at DESC"),
    ("ix_farming_activities_auth_date", "farming_activities", "auth_user_id, activity_date DESC, created_at DESC"),
    ("ix_messages_conv_created", "messages", "conversation_id, created_at"),
    ("ix_revoked_tokens_expires", "revoked_tokens", "expires_at"),
    ("ix_soil_records_auth_created", "soil_records", "auth_user_id, created_at DESC"),
    ("ix_weather_records_auth_fetched", "weather_records", "auth_user_id, fetched_at DESC"),
)

PG_CHECK_CONSTRAINTS = (
    ("users", "users_email_normalized_check", "email = lower(btrim(email)) AND length(email) >= 5"),
    ("users", "users_preferred_language_check", f"preferred_language IN ({ALLOWED_LANGUAGES_SQL})"),
    ("users", "users_supabase_no_local_password_check", "auth_user_id IS NULL OR password_hash IS NULL"),
    ("users", "users_token_version_check", "token_version >= 1"),
    ("farmer_profiles", "farmer_profiles_farm_size_acres_check", "farm_size_acres > 0"),
    ("farmer_profiles", "farmer_profiles_farm_size_max_check", "farm_size_acres <= 10000"),
    ("farmer_profiles", "farmer_profiles_main_crops_array_check", "jsonb_typeof(main_crops) = 'array'"),
    ("farmer_profiles", "farmer_profiles_preferred_language_check", f"preferred_language IN ({ALLOWED_LANGUAGES_SQL})"),
    ("farms", "farms_area_acres_check", "area_acres > 0"),
    ("farms", "farms_area_max_check", "area_acres <= 10000"),
    ("farms", "farms_latitude_check", "latitude IS NULL OR (latitude >= -90 AND latitude <= 90)"),
    ("farms", "farms_longitude_check", "longitude IS NULL OR (longitude >= -180 AND longitude <= 180)"),
    ("farms", "farms_soil_ph_check", "soil_ph IS NULL OR (soil_ph >= 3.0 AND soil_ph <= 10.5)"),
    ("crops", "crops_growth_stage_check", "growth_stage IN ('seedling', 'vegetative', 'flowering', 'fruiting', 'ripening', 'harvest', 'dormant')"),
    ("crops", "crops_season_check", "season IN ('Kharif', 'Rabi', 'Zaid', 'Perennial', 'Whole Year', 'All')"),
    ("crops", "crops_status_check", "status IN ('active', 'harvested', 'failed', 'planned', 'archived')"),
    ("conversations", "conversations_language_check", f"language IN ({ALLOWED_LANGUAGES_SQL})"),
    ("messages", "messages_language_check", f"language IN ({ALLOWED_LANGUAGES_SQL})"),
    ("messages", "messages_role_check", "role IN ('user', 'assistant')"),
    ("disease_analyses", "disease_analyses_confidence_level_check", "confidence_level IN ('low', 'medium', 'high')"),
    ("disease_analyses", "disease_analyses_confidence_score_check", "confidence_score >= 0 AND confidence_score <= 1"),
    ("soil_records", "soil_records_nitrogen_kg_ha_check", "nitrogen_kg_ha IS NULL OR nitrogen_kg_ha >= 0"),
    ("soil_records", "soil_records_phosphorus_kg_ha_check", "phosphorus_kg_ha IS NULL OR phosphorus_kg_ha >= 0"),
    ("soil_records", "soil_records_potassium_kg_ha_check", "potassium_kg_ha IS NULL OR potassium_kg_ha >= 0"),
    ("soil_records", "soil_records_organic_carbon_pct_check", "organic_carbon_pct IS NULL OR organic_carbon_pct >= 0"),
    ("soil_records", "soil_records_soil_ph_check", "soil_ph IS NULL OR (soil_ph >= 3.0 AND soil_ph <= 10.5)"),
    (
        "weather_records",
        "weather_records_coords_metrics_check",
        "latitude >= -90 AND latitude <= 90 "
        "AND longitude >= -180 AND longitude <= 180 "
        "AND humidity_pct >= 0 AND humidity_pct <= 100 "
        "AND rain_probability_pct >= 0 AND rain_probability_pct <= 100 "
        "AND precipitation_mm >= 0 AND wind_speed_kmh >= 0",
    ),
    ("market_prices", "market_prices_bounds_check", "min_price >= 0 AND max_price >= min_price AND modal_price >= 0"),
    ("farming_alerts", "farming_alerts_alert_type_check", "alert_type IN ('weather', 'crop_reminder', 'soil', 'pest', 'market', 'system')"),
    ("farming_alerts", "farming_alerts_severity_check", "severity IN ('info', 'warning', 'high', 'critical')"),
    ("farming_activities", "farming_activities_status_check", "status IN ('planned', 'in_progress', 'completed', 'skipped')"),
)


def upgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name

    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column("password_hash", existing_type=sa.String(length=255), nullable=True)

    # Deduplicate market_prices before adding unique index on either dialect
    op.execute(
        sa.text(
            "DELETE FROM market_prices WHERE id NOT IN ("
            "SELECT MIN(id) FROM market_prices GROUP BY commodity, market, district, state, price_date, source"
            ")"
        )
    )

    for idx_name, table_name, cols_expr in ALL_COMPOSITE_INDEXES_COMMON:
        op.execute(sa.text(f"CREATE INDEX IF NOT EXISTS {idx_name} ON {table_name} ({cols_expr})"))

    op.execute(
        sa.text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_market_prices_entry "
            "ON market_prices (commodity, market, district, state, price_date, source)"
        )
    )

    if dialect != "postgresql":
        return

    # Normalize existing user rows safely before enforcing strict CHECK constraints
    op.execute(sa.text("UPDATE public.users SET email = lower(btrim(email)) WHERE email <> lower(btrim(email))"))
    op.execute(sa.text("UPDATE public.users SET password_hash = NULL WHERE auth_user_id IS NOT NULL AND password_hash IS NOT NULL"))

    # Partial indexes supported by PostgreSQL
    op.execute(
        sa.text(
            "CREATE INDEX IF NOT EXISTS ix_farming_alerts_auth_verified_read "
            "ON public.farming_alerts (auth_user_id, is_read, created_at DESC) "
            "WHERE verified = true"
        )
    )
    op.execute(
        sa.text(
            "CREATE INDEX IF NOT EXISTS ix_password_reset_tokens_active "
            "ON public.password_reset_tokens (user_id, expires_at) "
            "WHERE used_at IS NULL"
        )
    )

    # Drop redundant non-unique auth_user_id indexes when unique constraints exist
    op.execute(
        sa.text(
            """
            DO $mig$
            BEGIN
              IF EXISTS (
                SELECT 1 FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relname = 'users_auth_user_id_key'
              ) THEN
                DROP INDEX IF EXISTS public.ix_users_auth_user_id;
              END IF;
              IF EXISTS (
                SELECT 1 FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relname = 'farmer_profiles_auth_user_id_key'
              ) THEN
                DROP INDEX IF EXISTS public.ix_farmer_profiles_auth_user_id;
              END IF;
            END $mig$;
            """
        )
    )

    # Domain integrity CHECK constraints
    for table_name, con_name, expr in PG_CHECK_CONSTRAINTS:
        op.execute(
            sa.text(
                f"""
                DO $mig$
                BEGIN
                  IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint con
                    JOIN pg_class c ON c.oid = con.conrelid
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    WHERE n.nspname = 'public'
                      AND c.relname = '{table_name}'
                      AND con.conname = '{con_name}'
                  ) THEN
                    ALTER TABLE public.{table_name} ADD CONSTRAINT {con_name} CHECK ({expr});
                  END IF;
                END $mig$;
                """
            )
        )

    # Private maintenance schema and cleanup function
    op.execute(
        sa.text(
            """
            CREATE SCHEMA IF NOT EXISTS private;
            REVOKE ALL ON SCHEMA private FROM PUBLIC;

            CREATE OR REPLACE FUNCTION private.cleanup_expired_security_artifacts()
            RETURNS jsonb
            LANGUAGE plpgsql
            SECURITY DEFINER
            SET search_path = ''
            AS $fn$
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
            $fn$;
            """
        )
    )

    # Hardened vector similarity RPC when pgvector is installed
    op.execute(
        sa.text(
            """
            DO $mig$
            DECLARE
              v_ext_schema text;
            BEGIN
              SELECT n.nspname INTO v_ext_schema
              FROM pg_extension e
              JOIN pg_namespace n ON n.oid = e.extnamespace
              WHERE e.extname = 'vector';

              IF v_ext_schema IS NOT NULL THEN
                EXECUTE format($sql$
                  CREATE OR REPLACE FUNCTION public.match_knowledge_chunks(
                    query_embedding %1$I.vector(384),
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
                  AS $fn$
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
                      1.0 - (kc.embedding OPERATOR(%1$I.<=>) query_embedding)::double precision AS similarity
                    FROM public.knowledge_chunks kc
                    WHERE kc.embedding IS NOT NULL
                    ORDER BY kc.embedding OPERATOR(%1$I.<=>) query_embedding
                    LIMIT LEAST(GREATEST(match_count, 1), 20);
                  $fn$;
                $sql$, v_ext_schema);
              END IF;
            END $mig$;
            """
        )
    )

    # Supabase role privileges, alembic_version RLS, and storage privacy
    op.execute(
        sa.text(
            """
            DO $mig$
            BEGIN
              IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon')
                 AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated')
                 AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'service_role') THEN

                ALTER TABLE IF EXISTS public.alembic_version ENABLE ROW LEVEL SECURITY;
                DROP POLICY IF EXISTS "Deny direct API access to alembic_version" ON public.alembic_version;
                IF EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'public' AND c.relname = 'alembic_version') THEN
                  CREATE POLICY "Deny direct API access to alembic_version"
                    ON public.alembic_version
                    FOR ALL
                    TO anon, authenticated
                    USING (false)
                    WITH CHECK (false);
                END IF;

                DROP POLICY IF EXISTS knowledge_chunks_public_read ON public.knowledge_chunks;
                DROP POLICY IF EXISTS market_prices_public_read ON public.market_prices;

                REVOKE ALL ON SCHEMA private FROM PUBLIC, anon, authenticated;
                GRANT USAGE ON SCHEMA private TO service_role;
                REVOKE ALL ON FUNCTION private.cleanup_expired_security_artifacts() FROM PUBLIC, anon, authenticated;
                GRANT EXECUTE ON FUNCTION private.cleanup_expired_security_artifacts() TO service_role;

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

                IF EXISTS (
                  SELECT 1 FROM pg_proc p
                  JOIN pg_namespace n ON n.oid = p.pronamespace
                  WHERE n.nspname = 'public' AND p.proname = 'match_knowledge_chunks'
                ) THEN
                  EXECUTE 'GRANT EXECUTE ON FUNCTION public.match_knowledge_chunks TO authenticated, service_role';
                END IF;
              END IF;
            END $mig$;
            """
        )
    )

    # Private plant-images bucket & owner-folder policies
    op.execute(
        sa.text(
            """
            DO $mig$
            BEGIN
              IF EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'storage')
                 AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                UPDATE storage.buckets
                SET public = false,
                    file_size_limit = 5242880,
                    allowed_mime_types = ARRAY['image/jpeg', 'image/png', 'image/webp']
                WHERE id = 'plant-images';

                DROP POLICY IF EXISTS plant_images_select ON storage.objects;
                DROP POLICY IF EXISTS plant_images_insert ON storage.objects;
                DROP POLICY IF EXISTS plant_images_update ON storage.objects;
                DROP POLICY IF EXISTS plant_images_delete ON storage.objects;
                DROP POLICY IF EXISTS plant_images_owner_select ON storage.objects;
                DROP POLICY IF EXISTS plant_images_owner_insert ON storage.objects;
                DROP POLICY IF EXISTS plant_images_owner_update ON storage.objects;
                DROP POLICY IF EXISTS plant_images_owner_delete ON storage.objects;

                CREATE POLICY plant_images_owner_select
                  ON storage.objects FOR SELECT TO authenticated
                  USING (bucket_id = 'plant-images' AND (storage.foldername(name))[1] = ((SELECT auth.uid()))::text);

                CREATE POLICY plant_images_owner_insert
                  ON storage.objects FOR INSERT TO authenticated
                  WITH CHECK (bucket_id = 'plant-images' AND (storage.foldername(name))[1] = ((SELECT auth.uid()))::text);

                CREATE POLICY plant_images_owner_update
                  ON storage.objects FOR UPDATE TO authenticated
                  USING (bucket_id = 'plant-images' AND (storage.foldername(name))[1] = ((SELECT auth.uid()))::text)
                  WITH CHECK (bucket_id = 'plant-images' AND (storage.foldername(name))[1] = ((SELECT auth.uid()))::text);

                CREATE POLICY plant_images_owner_delete
                  ON storage.objects FOR DELETE TO authenticated
                  USING (bucket_id = 'plant-images' AND (storage.foldername(name))[1] = ((SELECT auth.uid()))::text);
              END IF;
            END $mig$;
            """
        )
    )

    # Supabase auth sync triggers, tenant ID-sync triggers, and strict RLS policies
    op.execute(
        sa.text(
            """
            DO $mig$
            BEGIN
              IF EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'auth')
                 AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN

                CREATE OR REPLACE FUNCTION public.handle_new_auth_user()
                RETURNS trigger
                LANGUAGE plpgsql
                SECURITY DEFINER
                SET search_path = ''
                AS $fn$
                DECLARE
                  v_user_id bigint;
                  v_name text;
                  v_state text;
                  v_district text;
                  v_lang text;
                  v_email text;
                BEGIN
                  v_email := COALESCE(NULLIF(lower(btrim(NEW.email)), ''), NEW.id::text || '@auth.invalid');
                  v_name := left(COALESCE(NULLIF(btrim(NEW.raw_user_meta_data ->> 'name'), ''), split_part(v_email, '@', 1)), 120);
                  v_state := left(COALESCE(NULLIF(btrim(NEW.raw_user_meta_data ->> 'state'), ''), 'Kerala'), 100);
                  v_district := left(COALESCE(NULLIF(btrim(NEW.raw_user_meta_data ->> 'district'), ''), 'Wayanad'), 100);
                  v_lang := lower(btrim(COALESCE(NEW.raw_user_meta_data ->> 'preferred_language', 'en')));
                  IF v_lang NOT IN ('en', 'hi', 'ml', 'ta', 'te', 'kn', 'mr', 'bn', 'pa', 'gu') THEN
                    v_lang := 'en';
                  END IF;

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
                $fn$;

                CREATE OR REPLACE FUNCTION public.handle_auth_user_updated()
                RETURNS trigger
                LANGUAGE plpgsql
                SECURITY DEFINER
                SET search_path = ''
                AS $fn$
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
                $fn$;

                IF NOT EXISTS (
                  SELECT 1 FROM pg_trigger t
                  JOIN pg_class c ON c.oid = t.tgrelid
                  JOIN pg_namespace n ON n.oid = c.relnamespace
                  WHERE n.nspname = 'auth' AND c.relname = 'users' AND t.tgname = 'on_auth_user_created'
                ) THEN
                  CREATE TRIGGER on_auth_user_created
                    AFTER INSERT ON auth.users
                    FOR EACH ROW EXECUTE FUNCTION public.handle_new_auth_user();
                END IF;

                IF NOT EXISTS (
                  SELECT 1 FROM pg_trigger t
                  JOIN pg_class c ON c.oid = t.tgrelid
                  JOIN pg_namespace n ON n.oid = c.relnamespace
                  WHERE n.nspname = 'auth' AND c.relname = 'users' AND t.tgname = 'on_auth_user_updated'
                ) THEN
                  CREATE TRIGGER on_auth_user_updated
                    AFTER UPDATE OF email, email_confirmed_at, confirmed_at ON auth.users
                    FOR EACH ROW EXECUTE FUNCTION public.handle_auth_user_updated();
                END IF;

                CREATE OR REPLACE FUNCTION public.sync_user_scoped_ids()
                RETURNS trigger
                LANGUAGE plpgsql
                SET search_path = ''
                AS $fn$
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
                $fn$;

                CREATE OR REPLACE FUNCTION public.sync_message_owner_ids()
                RETURNS trigger
                LANGUAGE plpgsql
                SET search_path = ''
                AS $fn$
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
                $fn$;
              END IF;
            END $mig$;
            """
        )
    )

    for tbl in USER_ID_SCOPED_TABLES:
        op.execute(
            sa.text(
                f"""
                DO $mig$
                BEGIN
                  IF EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'auth')
                     AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                    DROP TRIGGER IF EXISTS trg_{tbl}_sync_ids ON public.{tbl};
                    CREATE TRIGGER trg_{tbl}_sync_ids
                      BEFORE INSERT OR UPDATE ON public.{tbl}
                      FOR EACH ROW EXECUTE FUNCTION public.sync_user_scoped_ids();
                  END IF;
                END $mig$;
                """
            )
        )

    op.execute(
        sa.text(
            """
            DO $mig$
            BEGIN
              IF EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'auth')
                 AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                DROP TRIGGER IF EXISTS trg_messages_sync_ids ON public.messages;
                CREATE TRIGGER trg_messages_sync_ids
                  BEFORE INSERT OR UPDATE ON public.messages
                  FOR EACH ROW EXECUTE FUNCTION public.sync_message_owner_ids();

                -- Strict owner checks across direct, user-owned, farm-owned, and crop-owned policies
                DROP POLICY IF EXISTS farmer_profiles_owner_insert ON public.farmer_profiles;
                DROP POLICY IF EXISTS farmer_profiles_owner_update ON public.farmer_profiles;
                CREATE POLICY farmer_profiles_owner_insert ON public.farmer_profiles FOR INSERT TO authenticated
                  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = farmer_profiles.user_id AND u.auth_user_id = (SELECT auth.uid())));
                CREATE POLICY farmer_profiles_owner_update ON public.farmer_profiles FOR UPDATE TO authenticated
                  USING (auth_user_id = (SELECT auth.uid()))
                  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = farmer_profiles.user_id AND u.auth_user_id = (SELECT auth.uid())));

                DROP POLICY IF EXISTS farms_owner_insert ON public.farms;
                DROP POLICY IF EXISTS farms_owner_update ON public.farms;
                CREATE POLICY farms_owner_insert ON public.farms FOR INSERT TO authenticated
                  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = farms.user_id AND u.auth_user_id = (SELECT auth.uid())));
                CREATE POLICY farms_owner_update ON public.farms FOR UPDATE TO authenticated
                  USING (auth_user_id = (SELECT auth.uid()))
                  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = farms.user_id AND u.auth_user_id = (SELECT auth.uid())));

                DROP POLICY IF EXISTS conversations_owner_insert ON public.conversations;
                DROP POLICY IF EXISTS conversations_owner_update ON public.conversations;
                CREATE POLICY conversations_owner_insert ON public.conversations FOR INSERT TO authenticated
                  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = conversations.user_id AND u.auth_user_id = (SELECT auth.uid())));
                CREATE POLICY conversations_owner_update ON public.conversations FOR UPDATE TO authenticated
                  USING (auth_user_id = (SELECT auth.uid()))
                  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = conversations.user_id AND u.auth_user_id = (SELECT auth.uid())));

                DROP POLICY IF EXISTS weather_records_owner_insert ON public.weather_records;
                DROP POLICY IF EXISTS weather_records_owner_update ON public.weather_records;
                CREATE POLICY weather_records_owner_insert ON public.weather_records FOR INSERT TO authenticated
                  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = weather_records.user_id AND u.auth_user_id = (SELECT auth.uid())));
                CREATE POLICY weather_records_owner_update ON public.weather_records FOR UPDATE TO authenticated
                  USING (auth_user_id = (SELECT auth.uid()))
                  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = weather_records.user_id AND u.auth_user_id = (SELECT auth.uid())));

                DROP POLICY IF EXISTS farming_alerts_owner_insert ON public.farming_alerts;
                DROP POLICY IF EXISTS farming_alerts_owner_update ON public.farming_alerts;
                CREATE POLICY farming_alerts_owner_insert ON public.farming_alerts FOR INSERT TO authenticated
                  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = farming_alerts.user_id AND u.auth_user_id = (SELECT auth.uid())));
                CREATE POLICY farming_alerts_owner_update ON public.farming_alerts FOR UPDATE TO authenticated
                  USING (auth_user_id = (SELECT auth.uid()))
                  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.users u WHERE u.id = farming_alerts.user_id AND u.auth_user_id = (SELECT auth.uid())));

                DROP POLICY IF EXISTS crops_owner_insert ON public.crops;
                DROP POLICY IF EXISTS crops_owner_update ON public.crops;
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

                DROP POLICY IF EXISTS disease_analyses_owner_insert ON public.disease_analyses;
                DROP POLICY IF EXISTS disease_analyses_owner_update ON public.disease_analyses;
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

                DROP POLICY IF EXISTS crop_recommendations_owner_insert ON public.crop_recommendations;
                DROP POLICY IF EXISTS crop_recommendations_owner_update ON public.crop_recommendations;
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

                DROP POLICY IF EXISTS soil_records_owner_insert ON public.soil_records;
                DROP POLICY IF EXISTS soil_records_owner_update ON public.soil_records;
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

                DROP POLICY IF EXISTS farming_activities_owner_insert ON public.farming_activities;
                DROP POLICY IF EXISTS farming_activities_owner_update ON public.farming_activities;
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

                DROP POLICY IF EXISTS messages_owner_select ON public.messages;
                DROP POLICY IF EXISTS messages_owner_insert ON public.messages;
                DROP POLICY IF EXISTS messages_owner_update ON public.messages;
                DROP POLICY IF EXISTS messages_owner_delete ON public.messages;
                CREATE POLICY messages_owner_select ON public.messages FOR SELECT TO authenticated
                  USING (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.conversations c WHERE c.id = messages.conversation_id AND c.auth_user_id = (SELECT auth.uid())));
                CREATE POLICY messages_owner_insert ON public.messages FOR INSERT TO authenticated
                  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.conversations c WHERE c.id = messages.conversation_id AND c.auth_user_id = (SELECT auth.uid())));
                CREATE POLICY messages_owner_update ON public.messages FOR UPDATE TO authenticated
                  USING (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.conversations c WHERE c.id = messages.conversation_id AND c.auth_user_id = (SELECT auth.uid())))
                  WITH CHECK (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.conversations c WHERE c.id = messages.conversation_id AND c.auth_user_id = (SELECT auth.uid())));
                CREATE POLICY messages_owner_delete ON public.messages FOR DELETE TO authenticated
                  USING (auth_user_id = (SELECT auth.uid()) AND EXISTS (SELECT 1 FROM public.conversations c WHERE c.id = messages.conversation_id AND c.auth_user_id = (SELECT auth.uid())));
              END IF;
            END $mig$;
            """
        )
    )


def downgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name

    op.execute(sa.text("DROP INDEX IF EXISTS uq_market_prices_entry"))
    for idx_name, _, _ in ALL_COMPOSITE_INDEXES_COMMON:
        op.execute(sa.text(f"DROP INDEX IF EXISTS {idx_name}"))

    if dialect == "postgresql":
        op.execute(sa.text("DROP INDEX IF EXISTS public.ix_farming_alerts_auth_verified_read"))
        op.execute(sa.text("DROP INDEX IF EXISTS public.ix_password_reset_tokens_active"))

        for tbl in USER_ID_SCOPED_TABLES:
            op.execute(sa.text(f"DROP TRIGGER IF EXISTS trg_{tbl}_sync_ids ON public.{tbl}"))
        op.execute(sa.text("DROP TRIGGER IF EXISTS trg_messages_sync_ids ON public.messages"))
        op.execute(sa.text("DROP FUNCTION IF EXISTS public.sync_user_scoped_ids()"))
        op.execute(sa.text("DROP FUNCTION IF EXISTS public.sync_message_owner_ids()"))

        op.execute(
            sa.text(
                """
                DO $mig$
                BEGIN
                  IF EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'auth') THEN
                    DROP TRIGGER IF EXISTS on_auth_user_updated ON auth.users;
                  END IF;
                END $mig$;
                """
            )
        )
        op.execute(sa.text("DROP FUNCTION IF EXISTS public.handle_auth_user_updated()"))

        for table_name, con_name, _ in reversed(PG_CHECK_CONSTRAINTS):
            op.execute(sa.text(f"ALTER TABLE public.{table_name} DROP CONSTRAINT IF EXISTS {con_name}"))

        op.execute(
            sa.text(
                """
                DO $mig$
                BEGIN
                  IF EXISTS (
                    SELECT 1 FROM pg_class c
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    WHERE n.nspname = 'public' AND c.relname = 'alembic_version'
                  ) THEN
                    DROP POLICY IF EXISTS "Deny direct API access to alembic_version" ON public.alembic_version;
                    ALTER TABLE public.alembic_version DISABLE ROW LEVEL SECURITY;
                  END IF;
                END $mig$;
                """
            )
        )
        op.execute(sa.text("DROP FUNCTION IF EXISTS private.cleanup_expired_security_artifacts()"))
        op.execute(sa.text("DROP SCHEMA IF EXISTS private"))

    # Restore nullable=False only when no NULL password_hash rows exist
    null_pw_count = bind.execute(sa.text("SELECT COUNT(*) FROM users WHERE password_hash IS NULL")).scalar_one()
    if null_pw_count == 0:
        with op.batch_alter_table("users") as batch_op:
            batch_op.alter_column("password_hash", existing_type=sa.String(length=255), nullable=False)
