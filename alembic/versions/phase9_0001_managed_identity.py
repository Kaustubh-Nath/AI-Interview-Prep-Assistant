"""Store managed owner references and encrypted provider sessions."""
from alembic import op
import sqlalchemy as sa

revision = "phase9_0001"
down_revision = "phase7_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("managed_subject", sa.String(length=36)))
    op.create_index("ix_users_managed_subject", "users", ["managed_subject"], unique=True)
    op.add_column("auth_sessions", sa.Column("provider_session", sa.Text()))


def downgrade() -> None:
    op.drop_column("auth_sessions", "provider_session")
    op.drop_index("ix_users_managed_subject", table_name="users")
    op.drop_column("users", "managed_subject")
