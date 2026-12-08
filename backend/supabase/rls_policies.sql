-- =============================================================================
-- KrishiAI Supabase PostgreSQL Row-Level Security (RLS) & Storage Policies
-- Run in Supabase SQL Editor (idempotent) to enforce strict per-farmer DB isolation.
-- =============================================================================

-- 1. Ensure auth_user_id UUID column & index exist on all 12 user-scoped tables
DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'users',
        'farmer_profiles',
        'farms',
        'crops',
        'conversations',
        'messages',
        'disease_analyses',
        'weather_records',
        'farming_alerts',
        'crop_recommendations',
        'soil_records',
        'farming_activities'
    ]
    LOOP
        IF to_regclass(format('public.%I', tbl)) IS NOT NULL THEN
            EXECUTE format(
                'ALTER TABLE public.%I ADD COLUMN IF NOT EXISTS auth_user_id UUID',
                tbl
            );
            EXECUTE format(
                'CREATE INDEX IF NOT EXISTS %I ON public.%I (auth_user_id)',
                'ix_' || tbl || '_auth_user_id',
                tbl
            );
        END IF;
    END LOOP;
    IF to_regclass('public.messages') IS NOT NULL THEN
        ALTER TABLE public.messages ALTER COLUMN image_path TYPE TEXT;
    END IF;
    IF to_regclass('public.disease_analyses') IS NOT NULL THEN
        ALTER TABLE public.disease_analyses ALTER COLUMN image_url TYPE TEXT;
    END IF;
END
$$;

-- 2. Enable Row-Level Security on ALL 16 application tables
ALTER TABLE IF EXISTS public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.farmer_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.farms ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.crops ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.disease_analyses ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.weather_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.farming_alerts ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.crop_recommendations ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.soil_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.farming_activities ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.knowledge_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.market_prices ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.password_reset_tokens ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.revoked_tokens ENABLE ROW LEVEL SECURITY;

-- 3. Per-user isolation policies for standard user-scoped tables
DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'users',
        'farmer_profiles',
        'farms',
        'crops',
        'conversations',
        'disease_analyses',
        'weather_records',
        'farming_alerts',
        'crop_recommendations',
        'soil_records',
        'farming_activities'
    ]
    LOOP
        IF to_regclass(format('public.%I', tbl)) IS NOT NULL THEN
            EXECUTE format('DROP POLICY IF EXISTS %I ON public.%I', tbl || '_owner_select', tbl);
            EXECUTE format('DROP POLICY IF EXISTS %I ON public.%I', tbl || '_owner_insert', tbl);
            EXECUTE format('DROP POLICY IF EXISTS %I ON public.%I', tbl || '_owner_update', tbl);
            EXECUTE format('DROP POLICY IF EXISTS %I ON public.%I', tbl || '_owner_delete', tbl);

            EXECUTE format(
                'CREATE POLICY %I ON public.%I FOR SELECT TO authenticated USING (auth_user_id = (SELECT auth.uid()))',
                tbl || '_owner_select', tbl
            );
            EXECUTE format(
                'CREATE POLICY %I ON public.%I FOR INSERT TO authenticated WITH CHECK (auth_user_id = (SELECT auth.uid()))',
                tbl || '_owner_insert', tbl
            );
            EXECUTE format(
                'CREATE POLICY %I ON public.%I FOR UPDATE TO authenticated USING (auth_user_id = (SELECT auth.uid())) WITH CHECK (auth_user_id = (SELECT auth.uid()))',
                tbl || '_owner_update', tbl
            );
            EXECUTE format(
                'CREATE POLICY %I ON public.%I FOR DELETE TO authenticated USING (auth_user_id = (SELECT auth.uid()))',
                tbl || '_owner_delete', tbl
            );
        END IF;
    END LOOP;
END
$$;

-- 4. Messages: require BOTH caller auth_user_id match AND parent conversation ownership
DROP POLICY IF EXISTS messages_owner_select ON public.messages;
DROP POLICY IF EXISTS messages_owner_insert ON public.messages;
DROP POLICY IF EXISTS messages_owner_update ON public.messages;
DROP POLICY IF EXISTS messages_owner_delete ON public.messages;

CREATE POLICY messages_owner_select ON public.messages
    FOR SELECT TO authenticated
    USING (
        auth_user_id = (SELECT auth.uid())
        AND EXISTS (
            SELECT 1 FROM public.conversations c
            WHERE c.id = messages.conversation_id
              AND c.auth_user_id = (SELECT auth.uid())
        )
    );

CREATE POLICY messages_owner_insert ON public.messages
    FOR INSERT TO authenticated
    WITH CHECK (
        auth_user_id = (SELECT auth.uid())
        AND EXISTS (
            SELECT 1 FROM public.conversations c
            WHERE c.id = messages.conversation_id
              AND c.auth_user_id = (SELECT auth.uid())
        )
    );

CREATE POLICY messages_owner_update ON public.messages
    FOR UPDATE TO authenticated
    USING (
        auth_user_id = (SELECT auth.uid())
        AND EXISTS (
            SELECT 1 FROM public.conversations c
            WHERE c.id = messages.conversation_id
              AND c.auth_user_id = (SELECT auth.uid())
        )
    )
    WITH CHECK (
        auth_user_id = (SELECT auth.uid())
        AND EXISTS (
            SELECT 1 FROM public.conversations c
            WHERE c.id = messages.conversation_id
              AND c.auth_user_id = (SELECT auth.uid())
        )
    );

CREATE POLICY messages_owner_delete ON public.messages
    FOR DELETE TO authenticated
    USING (
        auth_user_id = (SELECT auth.uid())
        AND EXISTS (
            SELECT 1 FROM public.conversations c
            WHERE c.id = messages.conversation_id
              AND c.auth_user_id = (SELECT auth.uid())
        )
    );

-- 5. Shared read-only agronomic/market reference tables (authenticated read only; no client writes)
DROP POLICY IF EXISTS knowledge_chunks_auth_read ON public.knowledge_chunks;
CREATE POLICY knowledge_chunks_auth_read ON public.knowledge_chunks
    FOR SELECT TO authenticated
    USING (true);

DROP POLICY IF EXISTS market_prices_auth_read ON public.market_prices;
CREATE POLICY market_prices_auth_read ON public.market_prices
    FOR SELECT TO authenticated
    USING (true);

-- 6. Internal auth security tables: RLS enabled with ZERO anon/authenticated policies
-- (blocks all PostgREST client access to password_reset_tokens and revoked_tokens)
DROP POLICY IF EXISTS password_reset_tokens_deny_all ON public.password_reset_tokens;
DROP POLICY IF EXISTS revoked_tokens_deny_all ON public.revoked_tokens;

-- 7. RAG vector RPC (SECURITY INVOKER so RLS applies)
CREATE OR REPLACE FUNCTION public.match_knowledge_chunks(
    query_embedding vector(384),
    match_count integer DEFAULT 5
)
RETURNS TABLE (
    id integer,
    slug varchar,
    title varchar,
    category varchar,
    crop varchar,
    region varchar,
    source_name varchar,
    source_url varchar,
    content text,
    similarity double precision
)
LANGUAGE sql
STABLE
SECURITY INVOKER
SET search_path = public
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
        1 - (kc.embedding <=> query_embedding) AS similarity
    FROM public.knowledge_chunks kc
    WHERE kc.embedding IS NOT NULL
    ORDER BY kc.embedding <=> query_embedding
    LIMIT LEAST(GREATEST(match_count, 1), 20);
$$;

-- 8. Private Supabase Storage bucket & per-user folder isolation for plant-images
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
    'plant-images',
    'plant-images',
    false,
    5242880,
    ARRAY['image/jpeg', 'image/png', 'image/webp']
)
ON CONFLICT (id) DO UPDATE
SET public = false,
    file_size_limit = 5242880,
    allowed_mime_types = ARRAY['image/jpeg', 'image/png', 'image/webp'];

DROP POLICY IF EXISTS plant_images_owner_select ON storage.objects;
DROP POLICY IF EXISTS plant_images_owner_insert ON storage.objects;
DROP POLICY IF EXISTS plant_images_owner_update ON storage.objects;
DROP POLICY IF EXISTS plant_images_owner_delete ON storage.objects;

CREATE POLICY plant_images_owner_select ON storage.objects
    FOR SELECT TO authenticated
    USING (
        bucket_id = 'plant-images'
        AND (storage.foldername(name))[1] = (SELECT auth.uid())::text
    );

CREATE POLICY plant_images_owner_insert ON storage.objects
    FOR INSERT TO authenticated
    WITH CHECK (
        bucket_id = 'plant-images'
        AND (storage.foldername(name))[1] = (SELECT auth.uid())::text
    );

CREATE POLICY plant_images_owner_update ON storage.objects
    FOR UPDATE TO authenticated
    USING (
        bucket_id = 'plant-images'
        AND (storage.foldername(name))[1] = (SELECT auth.uid())::text
    )
    WITH CHECK (
        bucket_id = 'plant-images'
        AND (storage.foldername(name))[1] = (SELECT auth.uid())::text
    );

CREATE POLICY plant_images_owner_delete ON storage.objects
    FOR DELETE TO authenticated
    USING (
        bucket_id = 'plant-images'
        AND (storage.foldername(name))[1] = (SELECT auth.uid())::text
    );
