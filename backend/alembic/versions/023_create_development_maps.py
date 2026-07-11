"""Create development_maps table."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '023'
down_revision = '022'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'development_maps',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('development_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('source_type', sa.String(length=50), server_default='geojson', nullable=False),
        sa.Column('reference_file_path', sa.String(length=500), nullable=True),
        sa.Column('lot_match_field', sa.String(length=50), server_default='registry_number', nullable=False),
        sa.Column('viewport_config', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('metadata_json', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('imported_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['development_id'], ['developments.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('development_id', name='uq_development_maps_development_id'),
    )
    op.create_index('ix_development_maps_development_id', 'development_maps', ['development_id'])


def downgrade() -> None:
    op.drop_index('ix_development_maps_development_id', table_name='development_maps')
    op.drop_table('development_maps')
