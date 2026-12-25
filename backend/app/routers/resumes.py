import hashlib
import json
import logging
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from ..database import get_db
from ..models import CandidateProfile, ChatMessage, User
from ..schemas import ProfileUpdateRequest, ResumeTextRequest
from ..security import get_current_user, get_optional_user, is_demo_account
from ..serializers import profile_to_dict
from ..services.catalog import get_bundle, normalize_skill
from .. import config
from ..services import ratelimit, storage
from ..services.nlp_parser import ResumeFileError, extract_text_from_file, parse_resume
from ..services.profile_store import EDITABLE_FIELDS, degree_level, is_sample, record_edit, save_parsed, set_age, set_pursuing

log = logging.getLogger("careeratlas.resumes")

router = APIRouter(prefix="/api", tags=["Resumes & Profile"])


def _upsert_user_profile(db: Session, user: User, text: str, parsed: dict, sample: str = "") -> tuple[CandidateProfile, list[str]]:
    """Save a parse result as the user's profile -> (profile, names of manual entries that were kept)."""
    prof = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    if not prof:
        prof = CandidateProfile(user_id=user.id, is_pool=False)
        db.add(prof)
    kept = save_parsed(db, prof, user, text, parsed, sample)
    # Reset chat context when a fresh resume is analyzed
    db.query(ChatMessage).filter(ChatMessage.user_id == user.id).delete()
    db.commit()
    db.refresh(prof)
    return prof, kept


def _parse_limits(request: Request, user: Optional[User]) -> None:
    """Parsing is CPU-heavy: cap it per network and per account."""
    ratelimit.hit("parse:ip", ratelimit.client_ip(request), 30, 3600, "Too many resumes analysed from this network. Try again later.")
    if user:
        ratelimit.hit("parse:user", str(user.id), 30, 3600, "Too many resumes analysed. Try again later.")


def _extract_and_parse(ext: str, content: bytes) -> tuple[str, dict]:
    text = extract_text_from_file(f"resume.{ext}", content)
    if len(text.strip()) < 20:
        raise ResumeFileError("Extracted resume text is too short. Is this the right file?")
    return text, parse_resume(text)


@router.post("/resumes/upload")
async def upload_resume(
    request: Request,
    file: UploadFile = File(...),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    _parse_limits(request, user)
    max_bytes = int(config.MAX_UPLOAD_MB * 1024 * 1024)
    content = await file.read(max_bytes + 1)
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")
    if len(content) > max_bytes:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=f"File too large. Maximum upload size is {config.MAX_UPLOAD_MB:g} MB.")
    ext = storage.sniff_extension(file.filename or "", content)
    if ext is None:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Unsupported file. Upload a PDF, DOCX or plain-text resume.")

    digest = hashlib.sha256(content).hexdigest()
    if user:
        prof = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
        if prof and prof.resume_sha256 == digest:
            # identical file re-uploaded: keep the existing profile (and any manual edits)
            return {"text": prof.resume_text, "profile": profile_to_dict(prof), "duplicate": True}

    try:
        # PDF/DOCX parsing is synchronous CPU work: run it off the event loop
        text, parsed = await run_in_threadpool(_extract_and_parse, ext, content)
    except ResumeFileError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        log.warning("Resume extraction failed (%s, %s)", ext, type(exc).__name__)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Could not read this file. It may be damaged; try saving it again as PDF or DOCX.")

    if user:
        prof, kept = _upsert_user_profile(db, user, text, parsed)
        _store_original(db, prof, user, content, ext, file.filename or f"resume.{ext}", digest)
        return {"text": text, "profile": profile_to_dict(prof), "duplicate": False, "keptEdits": kept}
    return {"text": text, "profile": {**parsed, "resume_text": text}, "duplicate": False}


def _store_original(db: Session, prof: CandidateProfile, user: User, content: bytes, ext: str, filename: str, digest: str) -> None:
    """Keep the original file in object storage (if configured); replace any previous one."""
    prof.resume_sha256 = digest
    db.commit()
    backend = storage.get_storage()
    if backend is None:
        return
    key = storage.new_key(user.id, ext)
    try:
        backend.put(key, content, storage.CONTENT_TYPES[ext])
    except storage.StorageError as exc:
        # The parsed profile is already saved; the original file is optional
        log.warning("Resume file not stored for user %s: %s", user.id, exc)
        return
    old = prof.resume_file_key
    safe_name = "".join(c for c in filename if c.isprintable() and c not in '\\/"')[-200:] or f"resume.{ext}"
    prof.resume_file_key, prof.resume_file_name = key, safe_name
    prof.resume_file_type, prof.resume_file_size = ext, len(content)
    db.commit()
    if old and old != key:
        try:
            backend.delete(old)
        except storage.StorageError as exc:
            log.warning("Old resume file not deleted (%s)", exc)


@router.get("/resumes/file")
def download_resume_file(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prof = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    backend = storage.get_storage()
    if not prof or not prof.resume_file_key or backend is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No stored resume file")
    url = backend.download_url(prof.resume_file_key, prof.resume_file_name or "resume")
    if url:
        return {"url": url, "expiresInSeconds": 300}
    try:
        data = backend.get(prof.resume_file_key)
    except storage.StorageError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored resume file is unavailable")
    return Response(content=data, media_type=storage.CONTENT_TYPES.get(prof.resume_file_type or "txt", "application/octet-stream"),
                    headers={"Content-Disposition": 'attachment; filename="resume.' + (prof.resume_file_type or "txt") + '"',
                             "Cache-Control": "no-store"})


@router.delete("/resumes/file")
def delete_resume_file(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Delete the stored original file (the parsed profile stays until the user edits or replaces it)."""
    prof = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    if not prof or not prof.resume_file_key:
        return {"deleted": False}
    backend = storage.get_storage()
    if backend is not None:
        try:
            backend.delete(prof.resume_file_key)
        except storage.StorageError:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Could not delete the file right now. Please try again.")
    prof.resume_file_key = prof.resume_file_name = prof.resume_file_type = None
    prof.resume_file_size = None
    db.commit()
    return {"deleted": True}


@router.post("/resumes/analyze")
def analyze_resume(
    payload: ResumeTextRequest,
    request: Request,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    _parse_limits(request, user)
    text = payload.text.strip()[: config.MAX_RESUME_CHARS]
    if len(text) < 20:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Resume text is too short")
    parsed = parse_resume(text)
    if user:
        prof, kept = _upsert_user_profile(db, user, text, parsed)
        return {"text": text, "profile": profile_to_dict(prof), "keptEdits": kept}
    return {"text": text, "profile": {**parsed, "resume_text": text}}


@router.post("/resumes/sample/{sample_key}")
def load_sample_resume(
    sample_key: str,
    replace: bool = Query(default=False, description="Confirm replacing the resume already saved in this account"),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    samples = get_bundle()["SAMPLE_RESUMES"]
    if sample_key not in samples:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sample resume not found")
    if user and not replace and not is_demo_account(user.email):
        own = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
        if own and own.resume_text.strip() and not is_sample(own):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                                detail="You already have a resume here. Loading a sample would replace it and everything on your profile.")
    text = samples[sample_key]
    parsed = parse_resume(text)
    if user:
        prof, _ = _upsert_user_profile(db, user, text, parsed, sample=sample_key)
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

    before = profile_to_dict(prof)
    age = payload.age if "age" in payload.model_fields_set else before["age"]
    years = payload.years if payload.years is not None else prof.years
    if (payload.age is not None or payload.years is not None) and age and years and years > age - 14:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                            detail=f"{years:g} years of experience is not possible at age {age}")

    if payload.name is not None:
        prof.name = payload.name.strip()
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
        prof.level = degree_level(db, degs)
    if payload.pursuing is not None:
        set_pursuing(prof, payload.pursuing)
    if payload.years is not None:
        prof.years = float(payload.years)
    if "age" in payload.model_fields_set:
        set_age(prof, payload.age)
    if payload.category is not None:
        prof.category = payload.category
    if payload.pwd is not None:
        prof.pwd = bool(payload.pwd)
    if payload.resume_text is not None:
        prof.resume_text = payload.resume_text[: config.MAX_RESUME_CHARS]
        prof.words = len(payload.resume_text.split())
    after = profile_to_dict(prof)
    for field in EDITABLE_FIELDS + ("skills", "degrees"):
        record_edit(prof, field, before[field], after[field])  # a later upload keeps what was changed here

    db.commit()
    db.refresh(prof)
    return {"profile": profile_to_dict(prof)}
