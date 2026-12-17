import json
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CandidateProfile, ChatMessage, User
from ..schemas import ProfileUpdateRequest, ResumeTextRequest
from ..security import get_current_user, get_optional_user
from ..serializers import profile_to_dict
from ..services.catalog import get_bundle, get_degrees_map, normalize_skill
from ..services.nlp_parser import extract_text_from_file, parse_resume

router = APIRouter(prefix="/api", tags=["Resumes & Profile"])


def _upsert_user_profile(db: Session, user: User, text: str, parsed: dict) -> CandidateProfile:
    prof = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    if not prof:
        prof = CandidateProfile(user_id=user.id, is_pool=False)
        db.add(prof)
    prof.resume_text = text
    prof.name = parsed["name"]
    prof.email = parsed["email"] or user.email
    prof.phone = parsed["phone"]
    prof.skills_json = json.dumps(parsed["skills"])
    prof.degrees_json = json.dumps(parsed["degrees"])
    prof.level = float(parsed["level"])
    prof.years = float(parsed["years"])
    prof.age = parsed["age"]
    prof.category = parsed["category"]
    prof.pwd = bool(parsed["pwd"])
    prof.exec_flag = bool(parsed["exec"])
    prof.words = int(parsed["words"])
    prof.details_json = json.dumps(parsed.get("details") or {})
    # Reset chat context when a fresh resume is analyzed
    db.query(ChatMessage).filter(ChatMessage.user_id == user.id).delete()
    db.commit()
    db.refresh(prof)
    return prof


@router.post("/resumes/upload")
async def upload_resume(
    file: UploadFile = File(...),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")
    try:
        text = extract_text_from_file(file.filename or "resume.txt", content)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Could not extract text: {exc}")

    if len(text.strip()) < 20:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Extracted resume text is too short")

    parsed = parse_resume(text)
    if user:
        prof = _upsert_user_profile(db, user, text, parsed)
        return {"text": text, "profile": profile_to_dict(prof)}
    return {"text": text, "profile": {**parsed, "resume_text": text}}


@router.post("/resumes/analyze")
def analyze_resume(
    payload: ResumeTextRequest,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    text = payload.text.strip()
    if len(text) < 20:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Resume text is too short")
    parsed = parse_resume(text)
    if user:
        prof = _upsert_user_profile(db, user, text, parsed)
        return {"text": text, "profile": profile_to_dict(prof)}
    return {"text": text, "profile": {**parsed, "resume_text": text}}


@router.post("/resumes/sample/{sample_key}")
def load_sample_resume(
    sample_key: str,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    samples = get_bundle()["SAMPLE_RESUMES"]
    if sample_key not in samples:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sample resume not found")
    text = samples[sample_key]
    parsed = parse_resume(text)
    if user:
        prof = _upsert_user_profile(db, user, text, parsed)
        return {"text": text, "profile": profile_to_dict(prof)}
    return {"text": text, "profile": {**parsed, "resume_text": text}}


@router.get("/profile")
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prof = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    if not prof:
        return {"profile": None}
    return {"profile": profile_to_dict(prof)}


@router.put("/profile")
def update_profile(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    if not prof:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Upload or analyze a resume first")

    deg_map = get_degrees_map()
    if payload.name is not None:
        prof.name = payload.name.strip() or prof.name
    if payload.email is not None:
        prof.email = payload.email.strip()
    if payload.phone is not None:
        prof.phone = payload.phone.strip()
    if payload.skills is not None:
        normed = []
        seen = set()
        for raw in payload.skills:
            s = normalize_skill(raw)
            if s and s not in seen:
                seen.add(s)
                normed.append(s)
        prof.skills_json = json.dumps(normed)
    if payload.degrees is not None:
        degs = list(dict.fromkeys(d for d in payload.degrees if d))
        prof.degrees_json = json.dumps(degs)
        prof.level = max([0.0] + [float(deg_map.get(d, {}).get("level", 0)) for d in degs])
    if payload.years is not None:
        prof.years = float(payload.years)
    if "age" in payload.model_fields_set:
        prof.age = payload.age
    if payload.category is not None:
        prof.category = payload.category
    if payload.pwd is not None:
        prof.pwd = bool(payload.pwd)
    if payload.resume_text is not None:
        prof.resume_text = payload.resume_text
        prof.words = len(payload.resume_text.split())

    db.commit()
    db.refresh(prof)
    return {"profile": profile_to_dict(prof)}
