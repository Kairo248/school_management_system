"""Add gender and update consent_status allowed values.

Revision ID: b7c4e2a91f10
Revises: 528ea3537ac6
Create Date: 2026-08-06
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b7c4e2a91f10"
down_revision: Union[str, Sequence[str], None] = "528ea3537ac6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1) Add gender as nullable first so existing rows can be backfilled
    op.execute(
        """
        ALTER TABLE students
        ADD COLUMN gender ENUM('male', 'female', 'prefer_not_to_say') NULL
        AFTER date_of_birth
        """
    )
    op.execute(
        """
        UPDATE students
        SET gender = 'prefer_not_to_say'
        WHERE gender IS NULL
        """
    )
    op.execute(
        """
        ALTER TABLE students
        MODIFY COLUMN gender ENUM('male', 'female', 'prefer_not_to_say') NOT NULL
        """
    )

    # 2) Migrate consent_status values safely via VARCHAR bridge
    op.execute(
        """
        ALTER TABLE students
        MODIFY COLUMN consent_status VARCHAR(32) NOT NULL
        """
    )
    op.execute(
        """
        UPDATE students
        SET consent_status = CASE
            WHEN LOWER(consent_status) IN ('granted', 'yes') THEN 'yes'
            WHEN LOWER(consent_status) IN ('revoked', 'no') THEN 'no'
            WHEN LOWER(consent_status) IN ('not_required', 'not required') THEN 'not_required'
            ELSE 'pending'
        END
        """
    )
    op.execute(
        """
        ALTER TABLE students
        MODIFY COLUMN consent_status
        ENUM('yes', 'no', 'not_required', 'pending') NOT NULL DEFAULT 'pending'
        """
    )


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE students
        MODIFY COLUMN consent_status VARCHAR(32) NOT NULL
        """
    )
    op.execute(
        """
        UPDATE students
        SET consent_status = CASE
            WHEN consent_status = 'yes' THEN 'GRANTED'
            WHEN consent_status = 'no' THEN 'REVOKED'
            ELSE 'PENDING'
        END
        """
    )
    op.execute(
        """
        ALTER TABLE students
        MODIFY COLUMN consent_status
        ENUM('PENDING', 'GRANTED', 'REVOKED') NOT NULL
        """
    )
    op.execute("ALTER TABLE students DROP COLUMN gender")
