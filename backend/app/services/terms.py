from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from app.models.term import PointRule, Term
from app.models.wallet import WalletEarningRule
from app.schemas.terms import (
    PointRulesPublic,
    PointRulesUpsert,
    TermPublic,
    WalletEarningRulesPublic,
    WalletEarningRulesUpsert,
)


def _first_or_none(items: list):
    return items[0] if items else None


def serialize_term(term: Term) -> TermPublic:
    point_rule = _first_or_none(list(term.point_rules)) if term.point_rules is not None else None
    wallet_rule = (
        _first_or_none(list(term.wallet_earning_rules))
        if term.wallet_earning_rules is not None
        else None
    )
    return TermPublic(
        id=term.id,
        term_name=term.term_name,
        year=term.year,
        start_date=term.start_date,
        end_date=term.end_date,
        is_active=term.is_active,
        point_rules=PointRulesPublic.model_validate(point_rule) if point_rule else None,
        wallet_earning_rules=(
            WalletEarningRulesPublic.model_validate(wallet_rule) if wallet_rule else None
        ),
    )


def get_term_or_none(db: Session, term_id: int) -> Term | None:
    return db.scalar(
        select(Term)
        .options(
            joinedload(Term.point_rules),
            joinedload(Term.wallet_earning_rules),
        )
        .where(Term.id == term_id)
    )


def list_terms(db: Session) -> list[Term]:
    return list(
        db.scalars(
            select(Term)
            .options(
                joinedload(Term.point_rules),
                joinedload(Term.wallet_earning_rules),
            )
            .order_by(Term.year.desc(), Term.start_date.desc())
        )
        .unique()
        .all()
    )


def get_active_term(db: Session) -> Term | None:
    return db.scalar(
        select(Term)
        .options(
            joinedload(Term.point_rules),
            joinedload(Term.wallet_earning_rules),
        )
        .where(Term.is_active.is_(True))
        .order_by(Term.id.desc())
    )


def activate_term(db: Session, term: Term) -> Term:
    """
    Make this term active and deactivate others.

    Also syncs wallet_earning_rules.is_active so daily register
    credits use the active term's rules.
    """
    db.execute(update(Term).values(is_active=False))
    db.execute(update(WalletEarningRule).values(is_active=False))

    term.is_active = True
    wallet_rule = db.scalar(
        select(WalletEarningRule).where(WalletEarningRule.term_id == term.id)
    )
    if wallet_rule is not None:
        wallet_rule.is_active = True

    db.commit()
    refreshed = get_term_or_none(db, term.id)
    assert refreshed is not None
    return refreshed


def upsert_point_rules(db: Session, term_id: int, payload: PointRulesUpsert) -> PointRule:
    rule = db.scalar(select(PointRule).where(PointRule.term_id == term_id))
    if rule is None:
        rule = PointRule(term_id=term_id)
        db.add(rule)

    rule.attendance_weight = payload.attendance_weight
    rule.homework_weight = payload.homework_weight
    rule.uniform_weight = payload.uniform_weight
    db.commit()
    db.refresh(rule)
    return rule


def upsert_wallet_earning_rules(
    db: Session,
    term: Term,
    payload: WalletEarningRulesUpsert,
) -> WalletEarningRule:
    rule = db.scalar(select(WalletEarningRule).where(WalletEarningRule.term_id == term.id))
    if rule is None:
        rule = WalletEarningRule(term_id=term.id)
        db.add(rule)

    rule.attendance_weight = payload.attendance_weight
    rule.uniform_weight = payload.uniform_weight
    rule.homework_weight = payload.homework_weight
    rule.student_points_per_100 = payload.student_points_per_100
    rule.teacher_points_per_100 = payload.teacher_points_per_100
    # Active only if this term is the active term
    rule.is_active = bool(term.is_active)

    # If this term is active, ensure no other earning rules remain active
    if term.is_active:
        db.execute(
            update(WalletEarningRule)
            .where(WalletEarningRule.term_id != term.id)
            .values(is_active=False)
        )
        rule.is_active = True

    db.commit()
    db.refresh(rule)
    return rule
