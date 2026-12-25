from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CandidateProfile, User
from ..schemas import AtsRequest
from ..security import get_current_user, get_optional_user
from ..serializers import profile_to_dict
from ..services import ratelimit
from ..services.ats_engine import ats_check, improve_text
from ..services.nlp_parser import parse_resume
from ..services.profile_store import save_parsed

router = APIRouter(prefix="/api/ats", tags=["ATS & Resume Improvement"])


def _limits(request: Request, user: Optional[User]) -> None:
    """These checks parse the whole text. Signed-in users are counted per account, so people behind
    one shared address (a college, an office) do not use up each other's allowance."""
    msg = "Too many ATS checks. Try again in a few minutes."
    if user:
        ratelimit.hit("ats:user", str(user.id), 120, 600, msg)
    else:
        ratelimit.hit("ats:ip", ratelimit.client_ip(request), 30, 600, msg)


def _resolve_text(payload_text: Optional[str], user: Optional[User], db: Session) -> str:
    if payload_text and payload_text.strip():
        return payload_text
    if user:
        prof = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
        if prof and prof.resume_text:
            return prof.resume_text
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Resume text is required")


@router.post("/check")
def check_ats(
    payload: AtsRequest,
    request: Request,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    _limits(request, user)
    text = _resolve_text(payload.text, user, db)
    return ats_check(text, payload.role)


@router.post("/improve")
def improve_resume(
    payload: AtsRequest,
    request: Request,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    _limits(request, user)
    text = _resolve_text(payload.text, user, db)
    return improve_text(text)


@router.post("/apply-fixes")
def apply_ats_fixes(
    payload: AtsRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _limits(request, user)
    prof = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    if not prof:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Upload or analyze a resume first")

    source_text = payload.text if (payload.text and payload.text.strip()) else prof.resume_text
    improved = improve_text(source_text)
    parsed = parse_resume(improved["text"])

    # Rewording changes nothing about the person: entries made by hand on the Profile page stay
    save_parsed(db, prof, user, improved["text"], parsed, reworded=True)
    db.commit()
    db.refresh(prof)

    return {
        "text": improved["text"],
        "changes": improved["changes"],
        "profile": profile_to_dict(prof),
        "ats": ats_check(improved["text"], payload.role),
    }
