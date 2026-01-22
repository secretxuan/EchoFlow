"""Initial migration - Create all tables

Revision ID: 001_initial
Revises: 
Create Date: 2024-01-01 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from pgvector.sqlalchemy import Vector

# revision identifiers, used by Alembic.
revision: str = '001_initial'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 创建扩展
    op.execute('CREATE EXTENSION IF NOT EXISTS vector')
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    
    # 创建 users 表
    op.create_table(
        'users',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('email', sa.String(255), nullable=False, unique=True, index=True),
        sa.Column('hashed_password', sa.String(255), nullable=False),
        sa.Column('nickname', sa.String(100), nullable=True),
        sa.Column('avatar_url', sa.String(500), nullable=True),
        sa.Column('subscription_tier', sa.String(20), nullable=False, server_default='free'),
        sa.Column('subscription_expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('timezone', sa.String(50), nullable=False, server_default='Asia/Shanghai'),
        sa.Column('report_time_hour', sa.Integer, nullable=False, server_default='20'),
        sa.Column('privacy_settings', postgresql.JSONB, nullable=True),
        sa.Column('is_2fa_enabled', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('otp_secret', sa.String(100), nullable=True),
        sa.Column('is_active', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('is_verified', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
    )
    
    # 创建 events 表
    op.create_table(
        'events',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('timestamp', sa.DateTime(timezone=True), nullable=False, index=True),
        sa.Column('app_name', sa.String(100), nullable=True),
        sa.Column('app_bundle_id', sa.String(200), nullable=True),
        sa.Column('window_title', sa.Text, nullable=True),
        sa.Column('ocr_text', sa.Text, nullable=True),
        sa.Column('ocr_summary', sa.String(500), nullable=True),
        sa.Column('screenshot_url', sa.String(500), nullable=True),
        sa.Column('thumbnail_url', sa.String(500), nullable=True),
        sa.Column('p_hash', sa.String(64), nullable=True, index=True),
        sa.Column('privacy_level', sa.Integer, nullable=False, server_default='0'),
        sa.Column('activity_type', sa.String(50), nullable=True),
        sa.Column('embedding', Vector(768), nullable=True),
        sa.Column('event_metadata', postgresql.JSONB, nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
    )
    
    # 创建 events 复合索引
    op.create_index('idx_events_user_timestamp', 'events', ['user_id', 'timestamp'])
    
    # 创建 HNSW 向量索引
    op.execute('''
        CREATE INDEX idx_events_embedding_hnsw ON events 
        USING hnsw (embedding vector_cosine_ops) 
        WITH (m = 16, ef_construction = 64)
    ''')
    
    # 创建 daily_reports 表
    op.create_table(
        'daily_reports',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('report_date', sa.DateTime(timezone=True), nullable=False),
        sa.Column('content', sa.Text, nullable=False),
        sa.Column('executive_summary', sa.Text, nullable=True),
        sa.Column('key_achievements', postgresql.JSONB, nullable=True),
        sa.Column('time_distribution', postgresql.JSONB, nullable=True),
        sa.Column('productivity_score', sa.Float, nullable=True),
        sa.Column('focus_curve', postgresql.JSONB, nullable=True),
        sa.Column('status', sa.String(20), nullable=False, server_default='draft'),
        sa.Column('is_shared', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('share_token', sa.String(100), nullable=True, unique=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
    )
    
    op.create_index('idx_reports_user_date', 'daily_reports', ['user_id', 'report_date'])
    
    # 创建 otp_codes 表
    op.create_table(
        'otp_codes',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('email', sa.String(255), nullable=False, index=True),
        sa.Column('code', sa.String(10), nullable=False),
        sa.Column('purpose', sa.String(50), nullable=False),
        sa.Column('is_used', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
    )
    
    # 创建 user_devices 表
    op.create_table(
        'user_devices',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('device_id', sa.String(100), nullable=False),
        sa.Column('device_name', sa.String(200), nullable=True),
        sa.Column('device_type', sa.String(50), nullable=False),
        sa.Column('os_info', sa.String(200), nullable=True),
        sa.Column('is_trusted', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('last_used_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
    )
    
    op.create_index('idx_user_devices_user_device', 'user_devices', ['user_id', 'device_id'], unique=True)
    
    # 创建 updated_at 触发器函数
    op.execute('''
        CREATE OR REPLACE FUNCTION update_updated_at_column()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = CURRENT_TIMESTAMP;
            RETURN NEW;
        END;
        $$ language 'plpgsql';
    ''')
    
    # 为 users 表添加触发器
    op.execute('''
        CREATE TRIGGER update_users_updated_at
        BEFORE UPDATE ON users
        FOR EACH ROW
        EXECUTE FUNCTION update_updated_at_column();
    ''')
    
    # 为 daily_reports 表添加触发器
    op.execute('''
        CREATE TRIGGER update_daily_reports_updated_at
        BEFORE UPDATE ON daily_reports
        FOR EACH ROW
        EXECUTE FUNCTION update_updated_at_column();
    ''')


def downgrade() -> None:
    op.execute('DROP TRIGGER IF EXISTS update_daily_reports_updated_at ON daily_reports')
    op.execute('DROP TRIGGER IF EXISTS update_users_updated_at ON users')
    op.execute('DROP FUNCTION IF EXISTS update_updated_at_column()')
    
    op.drop_table('user_devices')
    op.drop_table('otp_codes')
    op.drop_table('daily_reports')
    op.drop_table('events')
    op.drop_table('users')

