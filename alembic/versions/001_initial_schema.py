"""Initial schema for sources, assets, articles, and article_tickers

Revision ID: 001_initial_schema
Revises:
Create Date: 2026-12-18 15:30:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "001_initial_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("url", sa.Text(), nullable=False, unique=True),
        sa.Column(
            "kind",
            sa.String(length=32),
            nullable=False,
            server_default=sa.text("'rss'"),
        ),
        sa.Column(
            "enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column("last_fetched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )

    op.create_table(
        "assets",
        sa.Column("ticker", sa.String(length=16), primary_key=True, nullable=False),
        sa.Column("company_name", sa.String(length=255), nullable=False),
        sa.Column(
            "aliases",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("sector", sa.String(length=120), nullable=False),
    )
    op.create_index("ix_assets_sector", "assets", ["sector"])

    op.create_table(
        "articles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("url_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("guid", sa.Text(), nullable=True),
        sa.Column(
            "source_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_name", sa.String(length=255), nullable=False),
        sa.Column("headline", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("sector", sa.String(length=120), nullable=True),
        sa.Column("theme", sa.String(length=120), nullable=True),
        sa.Column("sentiment", sa.String(length=32), nullable=True),
        sa.Column("sentiment_score", sa.Float(), nullable=True),
        sa.Column(
            "urgent",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "enrichment_status",
            sa.String(length=32),
            nullable=False,
            server_default=sa.text("'pending'"),
        ),
        sa.Column(
            "search_vector",
            postgresql.TSVECTOR(),
            sa.Computed(
                "to_tsvector('portuguese', coalesce(headline, '') || ' ' || coalesce(summary, ''))",
                persisted=True,
            ),
            nullable=True,
        ),
    )

    op.create_index("ix_articles_url_hash", "articles", ["url_hash"], unique=True)
    op.create_index("ix_articles_source_id", "articles", ["source_id"])
    op.create_index("ix_articles_source_name", "articles", ["source_name"])
    op.create_index("ix_articles_sector", "articles", ["sector"])
    op.create_index("ix_articles_sentiment", "articles", ["sentiment"])
    op.create_index("ix_articles_urgent", "articles", ["urgent"])
    op.create_index("ix_articles_enrichment_status", "articles", ["enrichment_status"])
    op.create_index(
        "ix_articles_published_id",
        "articles",
        [sa.desc("published_at"), sa.desc("id")],
    )
    op.create_index(
        "ix_articles_search_vector",
        "articles",
        ["search_vector"],
        postgresql_using="gin",
    )

    op.create_table(
        "article_tickers",
        sa.Column(
            "article_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("articles.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "ticker",
            sa.String(length=16),
            sa.ForeignKey("assets.ticker", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
    )
    op.create_index(
        "ix_article_tickers_ticker_article",
        "article_tickers",
        ["ticker", "article_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_article_tickers_ticker_article", table_name="article_tickers")
    op.drop_table("article_tickers")

    op.drop_index("ix_articles_search_vector", table_name="articles")
    op.drop_index("ix_articles_published_id", table_name="articles")
    op.drop_index("ix_articles_enrichment_status", table_name="articles")
    op.drop_index("ix_articles_urgent", table_name="articles")
    op.drop_index("ix_articles_sentiment", table_name="articles")
    op.drop_index("ix_articles_sector", table_name="articles")
    op.drop_index("ix_articles_source_name", table_name="articles")
    op.drop_index("ix_articles_source_id", table_name="articles")
    op.drop_index("ix_articles_url_hash", table_name="articles")
    op.drop_table("articles")

    op.drop_index("ix_assets_sector", table_name="assets")
    op.drop_table("assets")

    op.drop_table("sources")
