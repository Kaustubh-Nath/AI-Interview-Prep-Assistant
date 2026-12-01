"""Add owner-scoped active interviews."""
from alembic import op
import sqlalchemy as sa

revision = "phase7_0001"
down_revision = "phase6_0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "active_interviews",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("owner_id", sa.String(64), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(12), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("operation", sa.String(64)),
        sa.Column("last_operation", sa.String(64)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind IN ('practice','mock')", name="ck_active_kind"),
        sa.CheckConstraint("revision >= 1", name="ck_active_revision"),
    )
    op.create_index("ix_active_interviews_owner_id", "active_interviews", ["owner_id"])
    op.create_index("ix_active_interviews_expires_at", "active_interviews", ["expires_at"])


def downgrade():
    op.drop_table("active_interviews")
