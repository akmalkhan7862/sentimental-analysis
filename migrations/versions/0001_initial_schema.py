"""Initial schema for SQLite and Azure SQL.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-08 19:25:00

"""
from alembic import op
import sqlalchemy as sa


revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table("users"):
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("full_name", sa.Unicode(length=120), nullable=False),
            sa.Column("password_hash", sa.String(length=255), nullable=False),
            sa.Column("role", sa.String(length=20), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_users_email", "users", ["email"], unique=True)

    if not inspector.has_table("analysis_batches"):
        op.create_table(
            "analysis_batches",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("filename", sa.Unicode(length=255), nullable=False),
            sa.Column("analysis_mode", sa.String(length=20), nullable=False),
            sa.Column("total_rows", sa.Integer(), nullable=False),
            sa.Column("processed_rows", sa.Integer(), nullable=False),
            sa.Column("failed_rows", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(length=30), nullable=False),
            sa.Column("error_summary", sa.UnicodeText(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_analysis_batches_user_id", "analysis_batches", ["user_id"], unique=False)

    if not inspector.has_table("reviews"):
        op.create_table(
            "reviews",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("batch_id", sa.Integer(), nullable=True),
            sa.Column("product_name", sa.Unicode(length=150), nullable=True),
            sa.Column("product_category", sa.Unicode(length=100), nullable=True),
            sa.Column("review_text", sa.UnicodeText(), nullable=False),
            sa.Column("source", sa.String(length=20), nullable=False),
            sa.Column("original_rating", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["batch_id"], ["analysis_batches.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="NO ACTION"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_reviews_batch_id", "reviews", ["batch_id"], unique=False)
        op.create_index("ix_reviews_created_at", "reviews", ["created_at"], unique=False)
        op.create_index("ix_reviews_product_category", "reviews", ["product_category"], unique=False)
        op.create_index("ix_reviews_product_name", "reviews", ["product_name"], unique=False)
        op.create_index("ix_reviews_user_id", "reviews", ["user_id"], unique=False)

    if not inspector.has_table("sentiment_results"):
        op.create_table(
            "sentiment_results",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("review_id", sa.Integer(), nullable=False),
            sa.Column("engine", sa.String(length=20), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False),
            sa.Column("predicted_label", sa.String(length=20), nullable=True),
            sa.Column("confidence_positive", sa.Float(), nullable=True),
            sa.Column("confidence_neutral", sa.Float(), nullable=True),
            sa.Column("confidence_negative", sa.Float(), nullable=True),
            sa.Column("overall_confidence", sa.Float(), nullable=True),
            sa.Column("model_version", sa.String(length=64), nullable=True),
            sa.Column("latency_ms", sa.Integer(), nullable=True),
            sa.Column("details_json", sa.JSON(), nullable=True),
            sa.Column("error_message", sa.UnicodeText(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["review_id"], ["reviews.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("review_id", "engine", name="uq_review_engine"),
        )
        op.create_index("ix_sentiment_results_predicted_label", "sentiment_results", ["predicted_label"], unique=False)
        op.create_index("ix_sentiment_results_review_id", "sentiment_results", ["review_id"], unique=False)

    if not inspector.has_table("model_runs"):
        op.create_table(
            "model_runs",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("model_version", sa.String(length=64), nullable=False),
            sa.Column("algorithm", sa.String(length=100), nullable=False),
            sa.Column("dataset_name", sa.String(length=150), nullable=False),
            sa.Column("train_count", sa.Integer(), nullable=False),
            sa.Column("test_count", sa.Integer(), nullable=False),
            sa.Column("accuracy", sa.Float(), nullable=False),
            sa.Column("precision_macro", sa.Float(), nullable=False),
            sa.Column("recall_macro", sa.Float(), nullable=False),
            sa.Column("f1_macro", sa.Float(), nullable=False),
            sa.Column("classification_report_json", sa.JSON(), nullable=False),
            sa.Column("confusion_matrix_json", sa.JSON(), nullable=False),
            sa.Column("top_features_json", sa.JSON(), nullable=False),
            sa.Column("hyperparameters_json", sa.JSON(), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False),
            sa.Column("trained_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("model_version"),
        )


def downgrade():
    # Intentionally preserve data on accidental downgrade unless explicitly dropped
    op.drop_table("model_runs")
    op.drop_table("sentiment_results")
    op.drop_table("reviews")
    op.drop_table("analysis_batches")
    op.drop_table("users")
