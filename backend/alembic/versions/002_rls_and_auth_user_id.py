"""Add auth_user_id columns and conditional PostgreSQL Row-Level Security (RLS) policies.

Revision ID: 002_rls_and_auth_user_id
Revises: 001_initial_schema
Create Date: 2026-12-08 21:20:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "002_rls_and_auth_user_id"
down_revision: Union[str, Sequence[str], None] = "001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

USER_SCOPED_TABLES = [
    "users",
    "farmer_profiles",
    "farms",
    "crops",
    "conversations",
    "messages",
    "disease_analyses",
    "weather_records",
    "farming_alerts",
    "crop_recommendations",
    "soil_records",
    "farming_activities",
]

ALL_TABLES = [
    *USER_SCOPED_TABLES,
    "knowledge_chunks",
    "market_prices",
    "password_reset_tokens",
    "revoked_tokens",
]


def _auth_uuid_type(dialect_name: str):
    if dialect_name == "postgresql":
        return postgresql.UUID(as_uuid=False)
    return sa.String(36)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    col_type = _auth_uuid_type(bind.dialect.name)

    for tbl in USER_SCOPED_TABLES:
        cols = {c["name"] for c in inspector.get_columns(tbl)}
        if "auth_user_id" not in cols:
            op.add_column(tbl, sa.Column("auth_user_id", col_type, nullable=True))
        indexes = {idx["name"] for idx in inspector.get_indexes(tbl)}
        idx_name = f"ix_{tbl}_auth_user_id"
        if idx_name not in indexes:
            op.create_index(idx_name, tbl, ["auth_user_id"])

    if bind.dialect.name != "postgresql":
        return

    # Widen image_path and image_url from VARCHAR(255) to TEXT for long Supabase signed URLs
    if inspector.has_table("messages"):
        op.alter_column(
            "messages",
            "image_path",
            existing_type=sa.String(255),
            type_=sa.Text(),
            existing_nullable=True,
        )
    if inspector.has_table("disease_analyses"):
        op.alter_column(
            "disease_analyses",
            "image_url",
            existing_type=sa.String(255),
            type_=sa.Text(),
            existing_nullable=False,
        )

    for tbl in ALL_TABLES:
        op.execute(sa.text(f"ALTER TABLE public.{tbl} ENABLE ROW LEVEL SECURITY"))

    has_supabase_auth = bool(
        bind.execute(
            sa.text(
                """
                SELECT 1
                FROM pg_namespace n
                JOIN pg_proc p ON p.pronamespace = n.oid
                JOIN pg_roles r ON r.rolname = 'authenticated'
                WHERE n.nspname = 'auth' AND p.proname = 'uid'
                LIMIT 1
                """
            )
        ).scalar()
    )

    if has_supabase_auth:
        for tbl in USER_SCOPED_TABLES:
            for action in ("select", "insert", "update", "delete"):
                op.execute(sa.text(f"DROP POLICY IF EXISTS {tbl}_owner_{action} ON public.{tbl}"))

            if tbl == "messages":
                cond = (
                    "auth_user_id = (SELECT auth.uid()) AND EXISTS ("
                    "SELECT 1 FROM public.conversations c "
                    "WHERE c.id = messages.conversation_id AND c.auth_user_id = (SELECT auth.uid()))"
                )
            else:
                cond = "auth_user_id = (SELECT auth.uid())"

            op.execute(
                sa.text(
                    f"CREATE POLICY {tbl}_owner_select ON public.{tbl} FOR SELECT TO authenticated USING ({cond})"
                )
            )
            op.execute(
                sa.text(
                    f"CREATE POLICY {tbl}_owner_insert ON public.{tbl} FOR INSERT TO authenticated WITH CHECK ({cond})"
                )
            )
            op.execute(
                sa.text(
                    f"CREATE POLICY {tbl}_owner_update ON public.{tbl} FOR UPDATE TO authenticated USING ({cond}) WITH CHECK ({cond})"
                )
            )
            op.execute(
                sa.text(
                    f"CREATE POLICY {tbl}_owner_delete ON public.{tbl} FOR DELETE TO authenticated USING ({cond})"
                )
            )

        op.execute(sa.text("DROP POLICY IF EXISTS knowledge_chunks_auth_read ON public.knowledge_chunks"))
        op.execute(
            sa.text(
                "CREATE POLICY knowledge_chunks_auth_read ON public.knowledge_chunks FOR SELECT TO authenticated USING (true)"
            )
        )
        op.execute(sa.text("DROP POLICY IF EXISTS market_prices_auth_read ON public.market_prices"))
        op.execute(
            sa.text(
                "CREATE POLICY market_prices_auth_read ON public.market_prices FOR SELECT TO authenticated USING (true)"
            )
        )
    else:
        # Non-Supabase PostgreSQL: enable tenant isolation via session GUC app.current_user_id when set
        for tbl in USER_SCOPED_TABLES:
            if tbl == "users":
                cond = "id = NULLIF(current_setting('app.current_user_id', true), '')::integer"
            elif tbl == "messages":
                cond = (
                    "EXISTS (SELECT 1 FROM public.conversations c WHERE c.id = messages.conversation_id "
                    "AND c.user_id = NULLIF(current_setting('app.current_user_id', true), '')::integer)"
                )
            else:
                cond = "user_id = NULLIF(current_setting('app.current_user_id', true), '')::integer"

            op.execute(sa.text(f"DROP POLICY IF EXISTS {tbl}_app_isolation ON public.{tbl}"))
            op.execute(
                sa.text(
                    f"CREATE POLICY {tbl}_app_isolation ON public.{tbl} USING ({cond}) WITH CHECK ({cond})"
                )
            )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if bind.dialect.name == "postgresql":
        for tbl in USER_SCOPED_TABLES:
            for suffix in ("owner_select", "owner_insert", "owner_update", "owner_delete", "app_isolation"):
                op.execute(sa.text(f"DROP POLICY IF EXISTS {tbl}_{suffix} ON public.{tbl}"))
        op.execute(sa.text("DROP POLICY IF EXISTS knowledge_chunks_auth_read ON public.knowledge_chunks"))
        op.execute(sa.text("DROP POLICY IF EXISTS market_prices_auth_read ON public.market_prices"))
        for tbl in ALL_TABLES:
            op.execute(sa.text(f"ALTER TABLE public.{tbl} DISABLE ROW LEVEL SECURITY"))
        if inspector.has_table("disease_analyses"):
            op.alter_column(
                "disease_analyses",
                "image_url",
                existing_type=sa.Text(),
                type_=sa.String(255),
                existing_nullable=False,
            )
        if inspector.has_table("messages"):
            op.alter_column(
                "messages",
                "image_path",
                existing_type=sa.Text(),
                type_=sa.String(255),
                existing_nullable=True,
            )

    for tbl in USER_SCOPED_TABLES:
        indexes = {idx["name"] for idx in inspector.get_indexes(tbl)}
        idx_name = f"ix_{tbl}_auth_user_id"
        if idx_name in indexes:
            op.drop_index(idx_name, table_name=tbl)
        cols = {c["name"] for c in inspector.get_columns(tbl)}
        if "auth_user_id" in cols:
            op.drop_column(tbl, "auth_user_id")
