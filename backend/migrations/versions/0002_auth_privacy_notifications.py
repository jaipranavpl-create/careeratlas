"""auth hardening, candidate privacy, notifications

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-20

* users.token_version / email_verified / email_verified_at  (token revocation, verification)
* user_preferences.discoverable_at                           (explicit discovery consent)
  profile_visible / allow_recruiter_contact now default to false (private by default).
  Existing rows keep their stored flag, but discoverable_at is NULL for everyone, so no
  existing candidate is discoverable until they opt in again (they never gave explicit consent).
* candidate_profiles.resume_sha256                           (duplicate upload detection)
* private_jobs.recruiter_id index                            (recruiter-scoped queries)
* auth_codes, notifications tables

Downgrade drops exactly what upgrade adds (data in the new tables/columns is lost).
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: Union[str, Sequence[str], None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users", schema=None) as b:
        b.add_column(sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"))
        b.add_column(sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.false()))
        b.add_column(sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True))

    with op.batch_alter_table("user_preferences", schema=None) as b:
        b.add_column(sa.Column("discoverable_at", sa.DateTime(timezone=True), nullable=True))

    with op.batch_alter_table("candidate_profiles", schema=None) as b:
        b.add_column(sa.Column("resume_sha256", sa.String(length=64), nullable=True))

    with op.batch_alter_table("private_jobs", schema=None) as b:
        b.create_index("ix_private_jobs_recruiter_id", ["recruiter_id"], unique=False)

    op.create_table(
        "auth_codes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("purpose", sa.String(length=24), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column("attempts_left", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("auth_codes", schema=None) as b:
        b.create_index("ix_auth_codes_id", ["id"], unique=False)
        b.create_index("ix_auth_codes_user_id", ["user_id"], unique=False)
        b.create_index("ix_auth_codes_created_at", ["created_at"], unique=False)

    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("link", sa.String(length=200), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("notifications", schema=None) as b:
        b.create_index("ix_notifications_id", ["id"], unique=False)
        b.create_index("ix_notifications_user_id", ["user_id"], unique=False)
        b.create_index("ix_notifications_created_at", ["created_at"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("notifications", schema=None) as b:
        b.drop_index("ix_notifications_created_at")
        b.drop_index("ix_notifications_user_id")
        b.drop_index("ix_notifications_id")
    op.drop_table("notifications")
    with op.batch_alter_table("auth_codes", schema=None) as b:
        b.drop_index("ix_auth_codes_created_at")
        b.drop_index("ix_auth_codes_user_id")
        b.drop_index("ix_auth_codes_id")
    op.drop_table("auth_codes")
    with op.batch_alter_table("private_jobs", schema=None) as b:
        b.drop_index("ix_private_jobs_recruiter_id")
    with op.batch_alter_table("candidate_profiles", schema=None) as b:
        b.drop_column("resume_sha256")
    with op.batch_alter_table("user_preferences", schema=None) as b:
        b.drop_column("discoverable_at")
    with op.batch_alter_table("users", schema=None) as b:
        b.drop_column("email_verified_at")
        b.drop_column("email_verified")
        b.drop_column("token_version")
