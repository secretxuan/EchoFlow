"""reset embedding to 1024 dimensions (baai/bge-m3)

Revision ID: 002_embedding_dim
Revises: 001_initial
Create Date: 2026-01-23
"""
from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

# revision identifiers, used by Alembic.
revision = '002_embedding_dim'
down_revision = '001_initial'
branch_labels = None
depends_on = None


def upgrade() -> None:
    """
    重置 embedding 为 1024 维 (baai/bge-m3)
    清空所有 events 数据重新开始
    """
    # 1. 删除旧的 HNSW 索引
    op.drop_index('idx_events_embedding_hnsw', table_name='events', if_exists=True)
    
    # 2. 清空所有 events 数据（用户不在意）
    op.execute("TRUNCATE TABLE events CASCADE")
    
    # 3. 修改列的维度为 1024
    op.execute("ALTER TABLE events ALTER COLUMN embedding TYPE vector(1024)")
    
    # 4. 重建 HNSW 索引
    op.create_index(
        'idx_events_embedding_hnsw',
        'events',
        ['embedding'],
        postgresql_using='hnsw',
        postgresql_with={'m': 16, 'ef_construction': 64},
        postgresql_ops={'embedding': 'vector_cosine_ops'}
    )


def downgrade() -> None:
    """回退到 768 维"""
    # 1. 删除索引
    op.drop_index('idx_events_embedding_hnsw', table_name='events', if_exists=True)
    
    # 2. 清空数据
    op.execute("TRUNCATE TABLE events CASCADE")
    
    # 3. 修改列维度
    op.execute("ALTER TABLE events ALTER COLUMN embedding TYPE vector(768)")
    
    # 4. 重建索引
    op.create_index(
        'idx_events_embedding_hnsw',
        'events',
        ['embedding'],
        postgresql_using='hnsw',
        postgresql_with={'m': 16, 'ef_construction': 64},
        postgresql_ops={'embedding': 'vector_cosine_ops'}
    )
