"""Store MiniLM embeddings for GitHub signals."""

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision = "0002"
down_revision = "0001"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.add_column("raw_signals", sa.Column("embedding", Vector(384), nullable=True))


def downgrade():
    op.drop_column("raw_signals", "embedding")
