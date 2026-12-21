"""admin audit log, e-mail delivery log, preferred job skills

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-20

* admin_audit_log                     who changed what in the admin console (no personal data)
* email_events                        delivery status of transactional e-mail (no body, no code,
                                      masked recipient). 'accepted' is kept apart from 'delivered'
* private_jobs.preferred_skills_json  nice-to-have skills (bonus only; default '[]', so every
                                      existing job scores exactly as before)

Purely additive: no existing column, constraint or row is changed or removed.
Downgrade drops exactly what upgrade adds (rows in the two new tables, and any preferred
skills recruiters entered, are lost).
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: Union[str, Sequence[str], None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("private_jobs", schema=None) as b:
        b.add_column(sa.Column("preferred_skills_json", sa.Text(), nullable=False, server_default="[]"))

    op.create_table(
        "admin_audit_log",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("actor_id", sa.Integer(), nullable=True),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("target_type", sa.String(length=32), nullable=False),
        sa.Column("target_id", sa.String(length=64), nullable=False),
        sa.Column("detail_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("admin_audit_log", schema=None) as b:
        b.create_index("ix_admin_audit_log_actor_id", ["actor_id"], unique=False)
        b.create_index("ix_admin_audit_log_action", ["action"], unique=False)
        b.create_index("ix_admin_audit_log_created_at", ["created_at"], unique=False)

    op.create_table(
        "email_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("recipient_masked", sa.String(length=120), nullable=False),
        sa.Column("backend", sa.String(length=16), nullable=False),
        sa.Column("provider_message_id", sa.String(length=80), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("error", sa.String(length=160), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("email_events", schema=None) as b:
        b.create_index("ix_email_events_user_id", ["user_id"], unique=False)
        b.create_index("ix_email_events_provider_message_id", ["provider_message_id"], unique=False)
        b.create_index("ix_email_events_status", ["status"], unique=False)
        b.create_index("ix_email_events_created_at", ["created_at"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("email_events", schema=None) as b:
        b.drop_index("ix_email_events_created_at")
        b.drop_index("ix_email_events_status")
        b.drop_index("ix_email_events_provider_message_id")
        b.drop_index("ix_email_events_user_id")
    op.drop_table("email_events")
    with op.batch_alter_table("admin_audit_log", schema=None) as b:
        b.drop_index("ix_admin_audit_log_created_at")
        b.drop_index("ix_admin_audit_log_action")
        b.drop_index("ix_admin_audit_log_actor_id")
    op.drop_table("admin_audit_log")
    with op.batch_alter_table("private_jobs", schema=None) as b:
        b.drop_column("preferred_skills_json")
