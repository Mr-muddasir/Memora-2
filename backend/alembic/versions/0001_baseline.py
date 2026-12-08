"""Baseline relational schema (PRD §7.1): profiles, care_links, readings, reminders,
devices, passage_embeddings, immutable-role trigger, and all indexes.

Revision ID: 0001_baseline
Revises: None
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0001_baseline"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # Local-auth credentials table (used only when AUTH_PROVIDER=local; Supabase uses auth.users).
    op.execute(
        """
        CREATE TABLE local_auth_users (
            user_id uuid PRIMARY KEY,
            email text NOT NULL UNIQUE,
            password_hash text NOT NULL,
            email_verified boolean NOT NULL DEFAULT false,
            pending_email text NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )

    op.execute(
        """
        CREATE TABLE profiles (
            user_id uuid PRIMARY KEY,
            name text NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 100),
            role text NOT NULL CHECK (role IN ('doctor', 'patient', 'caretaker')),
            llm_consent_at timestamptz NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )

    # FR-M1-10: Role is immutable after registration.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_role_change() RETURNS trigger AS $$
        BEGIN
            IF NEW.role IS DISTINCT FROM OLD.role THEN
                RAISE EXCEPTION 'Role cannot be changed after registration';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_profiles_immutable_role
        BEFORE UPDATE ON profiles
        FOR EACH ROW EXECUTE FUNCTION prevent_role_change();
        """
    )

    op.execute(
        """
        CREATE TABLE care_links (
            link_id uuid PRIMARY KEY,
            patient_id uuid NOT NULL REFERENCES profiles(user_id) ON DELETE CASCADE,
            member_id uuid NOT NULL REFERENCES profiles(user_id) ON DELETE CASCADE,
            requester_role text NOT NULL CHECK (requester_role IN ('doctor', 'caretaker')),
            status text NOT NULL CHECK (status IN ('pending', 'active', 'declined', 'ended')),
            requested_at timestamptz NOT NULL DEFAULT now(),
            responded_at timestamptz NULL,
            ended_at timestamptz NULL,
            CHECK (patient_id <> member_id)
        )
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_care_links_open
        ON care_links (patient_id, member_id)
        WHERE status IN ('pending', 'active')
        """
    )
    op.execute("CREATE INDEX ix_care_links_patient_status ON care_links (patient_id, status)")
    op.execute("CREATE INDEX ix_care_links_member_status ON care_links (member_id, status)")

    op.execute(
        """
        CREATE TABLE health_readings (
            reading_id uuid PRIMARY KEY,
            patient_id uuid NOT NULL REFERENCES profiles(user_id) ON DELETE CASCADE,
            type text NOT NULL CHECK (type IN ('blood_pressure', 'blood_sugar')),
            value1 numeric NOT NULL,
            value2 numeric NULL,
            unit text NOT NULL,
            taken_at timestamptz NOT NULL,
            note text NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_health_readings_patient_taken ON health_readings (patient_id, taken_at DESC)"
    )

    op.execute(
        """
        CREATE TABLE reminders (
            reminder_id uuid PRIMARY KEY,
            patient_id uuid NOT NULL REFERENCES profiles(user_id) ON DELETE CASCADE,
            created_by uuid NOT NULL REFERENCES profiles(user_id) ON DELETE CASCADE,
            title text NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 200),
            category text NOT NULL CHECK (category IN ('appointment', 'daily_task', 'follow_up')),
            note text NULL,
            remind_at timestamptz NOT NULL,
            repeat text NOT NULL DEFAULT 'none' CHECK (repeat IN ('none', 'daily', 'weekly')),
            status text NOT NULL DEFAULT 'scheduled' CHECK (status IN ('scheduled', 'completed')),
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX ix_reminders_patient_remind ON reminders (patient_id, remind_at)")

    op.execute(
        """
        CREATE TABLE devices (
            device_id uuid PRIMARY KEY,
            user_id uuid NOT NULL REFERENCES profiles(user_id) ON DELETE CASCADE,
            fcm_token text NOT NULL,
            platform text NOT NULL DEFAULT 'android',
            updated_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (user_id, fcm_token)
        )
        """
    )

    op.execute(
        """
        CREATE TABLE passage_embeddings (
            passage_id uuid PRIMARY KEY,
            owner_id uuid NOT NULL REFERENCES profiles(user_id) ON DELETE CASCADE,
            memory_id uuid NOT NULL,
            embedding vector(384) NOT NULL
        )
        """
    )
    op.execute("CREATE INDEX ix_passage_embeddings_owner ON passage_embeddings (owner_id)")
    op.execute("CREATE INDEX ix_passage_embeddings_memory ON passage_embeddings (memory_id)")
    op.execute(
        """
        CREATE INDEX ix_passage_embeddings_hnsw
        ON passage_embeddings USING hnsw (embedding vector_cosine_ops)
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS passage_embeddings")
    op.execute("DROP TABLE IF EXISTS devices")
    op.execute("DROP TABLE IF EXISTS reminders")
    op.execute("DROP TABLE IF EXISTS health_readings")
    op.execute("DROP TABLE IF EXISTS care_links")
    op.execute("DROP TRIGGER IF EXISTS trg_profiles_immutable_role ON profiles")
    op.execute("DROP FUNCTION IF EXISTS prevent_role_change()")
    op.execute("DROP TABLE IF EXISTS profiles")
    op.execute("DROP TABLE IF EXISTS local_auth_users")
