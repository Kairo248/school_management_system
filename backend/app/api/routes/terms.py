from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.enums import UserRole
from app.models.term import Term
from app.models.user import User
from app.schemas.terms import (
    PointRulesPublic,
    PointRulesUpsert,
    TermCreate,
    TermPublic,
    TermUpdate,
    WalletEarningRulesPublic,
    WalletEarningRulesUpsert,
)
from app.services.terms import (
    activate_term,
    get_active_term,
    get_term_or_none,
    list_terms,
    serialize_term,
    upsert_point_rules,
    upsert_wallet_earning_rules,
)

router = APIRouter(prefix="/terms", tags=["terms"])


def _get_term_or_404(db: Session, term_id: int) -> Term:
    term = get_term_or_none(db, term_id)
    if term is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Term not found")
    return term


@router.post("", response_model=TermPublic, status_code=status.HTTP_201_CREATED)
def create_term(
    payload: TermCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> TermPublic:
    term = Term(
        term_name=payload.term_name.strip(),
        year=payload.year,
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_active=False,
    )
    db.add(term)
    db.commit()
    db.refresh(term)

    if payload.activate:
        term = activate_term(db, term)

    loaded = get_term_or_none(db, term.id)
    assert loaded is not None
    return serialize_term(loaded)


@router.get("", response_model=list[TermPublic])
def get_terms(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> list[TermPublic]:
    return [serialize_term(term) for term in list_terms(db)]


@router.get("/active", response_model=TermPublic)
def get_active_term_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TermPublic:
    """
    Active term for dashboards.

    Allowed for admin and teacher (read-only).
    """
    if current_user.role not in {UserRole.ADMIN, UserRole.TEACHER}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to perform this action",
        )

    term = get_active_term(db)
    if term is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active term found")
    return serialize_term(term)


@router.get("/{term_id}", response_model=TermPublic)
def get_term(
    term_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> TermPublic:
    return serialize_term(_get_term_or_404(db, term_id))


@router.put("/{term_id}", response_model=TermPublic)
def update_term(
    term_id: int,
    payload: TermUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> TermPublic:
    term = _get_term_or_404(db, term_id)

    if payload.term_name is not None:
        term.term_name = payload.term_name.strip()
    if payload.year is not None:
        term.year = payload.year

    start_date = payload.start_date if payload.start_date is not None else term.start_date
    end_date = payload.end_date if payload.end_date is not None else term.end_date
    if end_date < start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="end_date must be on or after start_date",
        )
    term.start_date = start_date
    term.end_date = end_date

    db.commit()
    loaded = get_term_or_none(db, term.id)
    assert loaded is not None
    return serialize_term(loaded)


@router.post("/{term_id}/activate", response_model=TermPublic)
def activate_term_endpoint(
    term_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> TermPublic:
    term = _get_term_or_404(db, term_id)
    activated = activate_term(db, term)
    return serialize_term(activated)


@router.get("/{term_id}/point-rules", response_model=PointRulesPublic)
def get_point_rules(
    term_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> PointRulesPublic:
    term = _get_term_or_404(db, term_id)
    rule = _first_point_rule(term)
    if rule is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Point rules not set")
    return PointRulesPublic.model_validate(rule)


@router.put("/{term_id}/point-rules", response_model=PointRulesPublic)
def put_point_rules(
    term_id: int,
    payload: PointRulesUpsert,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> PointRulesPublic:
    _get_term_or_404(db, term_id)
    rule = upsert_point_rules(db, term_id, payload)
    return PointRulesPublic.model_validate(rule)


@router.get("/{term_id}/wallet-earning-rules", response_model=WalletEarningRulesPublic)
def get_wallet_earning_rules(
    term_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> WalletEarningRulesPublic:
    term = _get_term_or_404(db, term_id)
    rule = _first_wallet_rule(term)
    if rule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Wallet earning rules not set",
        )
    return WalletEarningRulesPublic.model_validate(rule)


@router.put("/{term_id}/wallet-earning-rules", response_model=WalletEarningRulesPublic)
def put_wallet_earning_rules(
    term_id: int,
    payload: WalletEarningRulesUpsert,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> WalletEarningRulesPublic:
    term = _get_term_or_404(db, term_id)
    rule = upsert_wallet_earning_rules(db, term, payload)
    return WalletEarningRulesPublic.model_validate(rule)


def _first_point_rule(term: Term):
    rules = list(term.point_rules) if term.point_rules is not None else []
    return rules[0] if rules else None


def _first_wallet_rule(term: Term):
    rules = list(term.wallet_earning_rules) if term.wallet_earning_rules is not None else []
    return rules[0] if rules else None
