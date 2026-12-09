"""Extract Google OAuth full_name fallback in handle_new_auth_user trigger.

Revision ID: 004_google_oauth_name_sync
Revises: 003_senior_db_hardening
Create Date: 2026-04-20 00:10:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "004_google_oauth_name_sync"
down_revision: Union[str, None] = "003_senior_db_hardening"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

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
              END IF;
            END $mig$;
            """
        )
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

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
              END IF;
            END $mig$;
            """
        )
    )
