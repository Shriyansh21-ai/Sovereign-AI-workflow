"""create legacy GenAI tables required by active routes

The GenAI memory and session models are used by the legacy stream and agent-job
routes, but were previously registered only during application import and
therefore omitted from Alembic's model registry.

Revision ID: e4f5a6b7c8d9
Revises: d3e4f5a6b7c8
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect


revision: str = "e4f5a6b7c8d9"
down_revision: Union[str, Sequence[str], None] = "d3e4f5a6b7c8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


TABLES = {
    "genai_memory": [
        ("ix_genai_memory_id", ["id"]),
        ("ix_genai_memory_session_id", ["session_id"]),
    ],
    "genai_sessions": [
        ("ix_genai_sessions_id", ["id"]),
    ],
}


def _tables(insp):
    return set(insp.get_table_names())


def _indexes(insp, table):
    return {index["name"] for index in insp.get_indexes(table)}


def upgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)

    if "genai_memory" not in _tables(insp):
        op.create_table(
            "genai_memory",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("session_id", sa.String(), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("embedding", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )

    insp = inspect(bind)
    if "genai_sessions" not in _tables(insp):
        op.create_table(
            "genai_sessions",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column(
                "created_at",
                sa.TIMESTAMP(),
                server_default=sa.func.now(),
                nullable=True,
            ),
            sa.Column(
                "last_active_at",
                sa.TIMESTAMP(),
                server_default=sa.func.now(),
                nullable=True,
            ),
        )

    insp = inspect(bind)
    for table, indexes in TABLES.items():
        present = _indexes(insp, table)
        for name, columns in indexes:
            if name not in present:
                op.create_index(name, table, columns, unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)

    for table, indexes in TABLES.items():
        if table not in _tables(insp):
            continue
        present = _indexes(insp, table)
        for name, _columns in indexes:
            if name in present:
                op.drop_index(name, table_name=table)

    insp = inspect(bind)
    for table in ("genai_sessions", "genai_memory"):
        if table in _tables(insp):
            op.drop_table(table)
