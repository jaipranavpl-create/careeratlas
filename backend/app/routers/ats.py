import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CandidateProfile, User
from ..schemas import AtsRequest
from ..security import get_current_user, get_optional_user
from ..serializers import profile_to_dict
from ..services.ats_engine import ats_check, improve_text
from ..services.nlp_parser import parse_resume

router = APIRouter(prefix="/api/ats", tags=["ATS & Resume Improvement"])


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
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    text = _resolve_text(payload.text, user, db)
    return ats_check(text, payload.role)


@router.post("/improve")
def improve_resume(
    payload: AtsRequest,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    text = _resolve_text(payload.text, user, db)
    return improve_text(text)


@router.post("/apply-fixes")
def apply_ats_fixes(
    payload: AtsRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    if not prof:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Upload or analyze a resume first")

    source_text = payload.text if (payload.text and payload.text.strip()) else prof.resume_text
    improved = improve_text(source_text)
    parsed = parse_resume(improved["text"])

    prof.resume_text = improved["text"]
    prof.skills_json = json.dumps(parsed["skills"])
    prof.degrees_json = json.dumps(parsed["degrees"])
    prof.level = float(parsed["level"])
    prof.years = float(parsed["years"])
    prof.exec_flag = bool(parsed["exec"])
    prof.words = int(parsed["words"])
    db.commit()
    db.refresh(prof)

    return {
        "text": improved["text"],
        "changes": improved["changes"],
        "profile": profile_to_dict(prof),
        "ats": ats_check(improved["text"], payload.role),
    }
