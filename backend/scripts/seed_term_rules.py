"""
Seed one active academic term + scoring/earning rules.

Run from backend folder:

    .\\.venv\\Scripts\\python -m scripts.seed_term_rules
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.term import PointRule, Term
from app.models.wallet import WalletEarningRule


def seed_term_rules() -> None:
    db = SessionLocal()
    try:
        existing = db.scalar(select(Term).where(Term.is_active.is_(True)))
        if existing:
            rule = db.scalar(
                select(WalletEarningRule).where(WalletEarningRule.term_id == existing.id)
            )
            if rule and rule.is_active:
                print(f"Active term already seeded: {existing.term_name} {existing.year}")
                return
            if rule is None:
                db.add(
                    WalletEarningRule(
                        term_id=existing.id,
                        attendance_weight=Decimal("33.33"),
                        uniform_weight=Decimal("33.33"),
                        homework_weight=Decimal("33.34"),
                        student_points_per_100=100,
                        teacher_points_per_100=100,
                        is_active=True,
                    )
                )
                db.commit()
                print("Added wallet earning rules to existing active term")
                return

        # Deactivate any previous active terms for clarity
        for term in db.scalars(select(Term).where(Term.is_active.is_(True))).all():
            term.is_active = False

        term = Term(
            term_name="Term 1",
            year=2027,
            start_date=date(2027, 1, 15),
            end_date=date(2027, 4, 15),
            is_active=True,
        )
        db.add(term)
        db.flush()

        db.add(
            PointRule(
                term_id=term.id,
                attendance_weight=40,
                homework_weight=30,
                uniform_weight=30,
            )
        )
        db.add(
            WalletEarningRule(
                term_id=term.id,
                attendance_weight=Decimal("33.33"),
                uniform_weight=Decimal("33.33"),
                homework_weight=Decimal("33.34"),
                student_points_per_100=100,
                teacher_points_per_100=100,
                is_active=True,
            )
        )
        db.commit()
        print("Seeded Term 1 (2027) with point_rules + wallet_earning_rules")
    finally:
        db.close()


if __name__ == "__main__":
    seed_term_rules()
