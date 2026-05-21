"""initial schema

Revision ID: 0001
Revises:
Create Date: 2024-01-01 00:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "pacients",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nom", sa.String(length=100), nullable=False),
        sa.Column("cognom", sa.String(length=100), nullable=False),
        sa.Column("data_naixement", sa.String(length=20), nullable=True),
        sa.Column("email", sa.String(length=200), nullable=False),
        sa.Column("telefon", sa.String(length=30), nullable=True),
        sa.Column("telegram_username", sa.String(length=100), nullable=True),
        sa.Column("telegram_chat_id", sa.String(length=100), nullable=True),
        sa.Column("telegram_link_code", sa.String(length=10), nullable=True),
        sa.Column("telegram_link_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("language_preference", sa.String(length=5), nullable=False, server_default="ca"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_pacients_email", "pacients", ["email"])

    op.create_table(
        "metges",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nom", sa.String(length=100), nullable=False),
        sa.Column("cognom", sa.String(length=100), nullable=False),
        sa.Column("especialitat", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_metges_email", "metges", ["email"])

    estat_enum = sa.Enum("pendent", "confirmada", "cancellada", "completada", name="estatcita")
    contacte_enum = sa.Enum("email", "telegram", name="preferenciacontacte")

    op.create_table(
        "cites",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("pacient_id", sa.Integer(), nullable=False),
        sa.Column("metge_id", sa.Integer(), nullable=False),
        sa.Column("data_hora", sa.DateTime(timezone=True), nullable=False),
        sa.Column("durada_minuts", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("motiu", sa.Text(), nullable=True),
        sa.Column("estat", estat_enum, nullable=False, server_default="pendent"),
        sa.Column("preferencia_contacte", contacte_enum, nullable=False, server_default="email"),
        sa.Column("chatbot_summary", sa.Text(), nullable=True),
        sa.Column("chatbot_transcript", sa.JSON(), nullable=True),
        sa.Column("recordatori_email_enviat", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("recordatori_telegram_enviat", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["metge_id"], ["metges.id"]),
        sa.ForeignKeyConstraint(["pacient_id"], ["pacients.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cites_data_hora", "cites", ["data_hora"])


def downgrade() -> None:
    op.drop_table("cites")
    op.drop_table("metges")
    op.drop_table("pacients")
    sa.Enum(name="estatcita").drop(op.get_bind())
    sa.Enum(name="preferenciacontacte").drop(op.get_bind())
