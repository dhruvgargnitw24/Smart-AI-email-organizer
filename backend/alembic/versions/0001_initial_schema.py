"""Initial schema for users, emails, predictions, tasks, events, and history.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-27 18:05:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("user_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("encrypted_refresh_token", sa.Text(), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("user_id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "emails",
        sa.Column("email_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("gmail_message_id", sa.String(length=255), nullable=False),
        sa.Column("thread_id", sa.String(length=255), nullable=False),
        sa.Column("sender", sa.String(length=512), nullable=False),
        sa.Column("subject", sa.String(length=1000), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("email_id"),
        sa.UniqueConstraint("user_id", "gmail_message_id", name="uq_emails_user_gmail_msg"),
    )
    op.create_index("ix_emails_processed_at", "emails", ["processed_at"], unique=False)
    op.create_index("ix_emails_received_at", "emails", ["received_at"], unique=False)
    op.create_index("ix_emails_thread_id", "emails", ["thread_id"], unique=False)
    op.create_index("ix_emails_user_id", "emails", ["user_id"], unique=False)
    op.create_index("ix_emails_user_thread", "emails", ["user_id", "thread_id"], unique=False)

    op.create_table(
        "email_predictions",
        sa.Column("prediction_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("email_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=True),
        sa.Column("category_confidence", sa.Float(), nullable=True),
        sa.Column("urgency", sa.String(length=32), nullable=True),
        sa.Column("urgency_confidence", sa.Float(), nullable=True),
        sa.Column("reply_required", sa.String(length=16), nullable=True),
        sa.Column("reply_confidence", sa.Float(), nullable=True),
        sa.Column(
            "predicted_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["email_id"], ["emails.email_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("prediction_id"),
    )
    op.create_index("ix_email_predictions_category", "email_predictions", ["category"], unique=False)
    op.create_index("ix_email_predictions_email_id", "email_predictions", ["email_id"], unique=True)
    op.create_index("ix_email_predictions_urgency", "email_predictions", ["urgency"], unique=False)

    op.create_table(
        "tasks",
        sa.Column("task_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("source_email_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column("priority", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["source_email_id"], ["emails.email_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("task_id"),
    )
    op.create_index("ix_tasks_deadline", "tasks", ["deadline"], unique=False)
    op.create_index("ix_tasks_review_status", "tasks", ["review_status"], unique=False)
    op.create_index(
        "ix_tasks_review_status_status", "tasks", ["review_status", "status"], unique=False
    )
    op.create_index("ix_tasks_source_email_id", "tasks", ["source_email_id"], unique=False)

    op.create_table(
        "events",
        sa.Column("event_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("source_email_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("location", sa.String(length=500), nullable=True),
        sa.Column("meeting_link", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["source_email_id"], ["emails.email_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("event_id"),
    )
    op.create_index("ix_events_review_status", "events", ["review_status"], unique=False)
    op.create_index(
        "ix_events_review_status_status", "events", ["review_status", "status"], unique=False
    )
    op.create_index("ix_events_source_email_id", "events", ["source_email_id"], unique=False)
    op.create_index("ix_events_start_time", "events", ["start_time"], unique=False)

    op.create_table(
        "task_event_history",
        sa.Column("history_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("entity_type", sa.String(length=16), nullable=False),
        sa.Column("task_id", sa.Integer(), nullable=True),
        sa.Column("event_id", sa.Integer(), nullable=True),
        sa.Column("source_email_id", sa.Integer(), nullable=True),
        sa.Column("change_type", sa.String(length=32), nullable=False),
        sa.Column(
            "old_value",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=True,
        ),
        sa.Column(
            "new_value",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=True,
        ),
        sa.Column(
            "changed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(task_id IS NOT NULL AND event_id IS NULL) OR "
            "(task_id IS NULL AND event_id IS NOT NULL)",
            name="ck_history_exactly_one_target",
        ),
        sa.ForeignKeyConstraint(["event_id"], ["events.event_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_email_id"], ["emails.email_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.task_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("history_id"),
    )
    op.create_index(
        "ix_task_event_history_changed_at", "task_event_history", ["changed_at"], unique=False
    )
    op.create_index(
        "ix_task_event_history_event_id", "task_event_history", ["event_id"], unique=False
    )
    op.create_index(
        "ix_task_event_history_source_email_id",
        "task_event_history",
        ["source_email_id"],
        unique=False,
    )
    op.create_index(
        "ix_task_event_history_task_id", "task_event_history", ["task_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_task_event_history_task_id", table_name="task_event_history")
    op.drop_index("ix_task_event_history_source_email_id", table_name="task_event_history")
    op.drop_index("ix_task_event_history_event_id", table_name="task_event_history")
    op.drop_index("ix_task_event_history_changed_at", table_name="task_event_history")
    op.drop_table("task_event_history")

    op.drop_index("ix_events_start_time", table_name="events")
    op.drop_index("ix_events_source_email_id", table_name="events")
    op.drop_index("ix_events_review_status_status", table_name="events")
    op.drop_index("ix_events_review_status", table_name="events")
    op.drop_table("events")

    op.drop_index("ix_tasks_source_email_id", table_name="tasks")
    op.drop_index("ix_tasks_review_status_status", table_name="tasks")
    op.drop_index("ix_tasks_review_status", table_name="tasks")
    op.drop_index("ix_tasks_deadline", table_name="tasks")
    op.drop_table("tasks")

    op.drop_index("ix_email_predictions_urgency", table_name="email_predictions")
    op.drop_index("ix_email_predictions_email_id", table_name="email_predictions")
    op.drop_index("ix_email_predictions_category", table_name="email_predictions")
    op.drop_table("email_predictions")

    op.drop_index("ix_emails_user_thread", table_name="emails")
    op.drop_index("ix_emails_user_id", table_name="emails")
    op.drop_index("ix_emails_thread_id", table_name="emails")
    op.drop_index("ix_emails_received_at", table_name="emails")
    op.drop_index("ix_emails_processed_at", table_name="emails")
    op.drop_table("emails")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
