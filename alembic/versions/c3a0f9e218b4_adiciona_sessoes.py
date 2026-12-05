"""Adiciona sessões persistentes e protege a tabela no PostgreSQL."""
from alembic import op
import sqlalchemy as sa

revision = "c3a0f9e218b4"
down_revision = "f2b910a81c30"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "sessoes",
        sa.Column("jti", sa.String(36), primary_key=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("expira_em", sa.Integer(), nullable=False),
    )
    op.create_index("ix_sessoes_usuario_id", "sessoes", ["usuario_id"])
    op.create_index("ix_sessoes_expira_em", "sessoes", ["expira_em"])
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE sessoes ENABLE ROW LEVEL SECURITY")


def downgrade():
    op.drop_table("sessoes")
