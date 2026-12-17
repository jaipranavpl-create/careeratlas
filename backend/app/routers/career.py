from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CandidateProfile, ChatMessage, GovtJob, PrivateJob, User
from ..schemas import ChatRequest
from ..security import get_current_user
from ..serializers import govt_job_to_dict, private_job_to_dict, profile_to_dict
from ..services.ai import service as ai_service
from ..services.roadmap_assistant import build_govt_roadmap, build_private_roadmap, generate_assistant_reply, assistant_context

router = APIRouter(prefix="/api", tags=["Roadmap & AI Assistant"])


@router.get("/roadmap/private")
def private_roadmap(
    role: Optional[str] = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_row = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    if not prof_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Upload or analyze a resume first")
    profile = profile_to_dict(prof_row)
    return build_private_roadmap(profile, role)


@router.get("/roadmap/govt")
def govt_roadmap(
    govt_id: str = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_row = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    if not prof_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Upload or analyze a resume first")
    gjob = db.query(GovtJob).filter(GovtJob.id == govt_id).first()
    if not gjob:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Government job not found")
    return build_govt_roadmap(profile_to_dict(prof_row), govt_job_to_dict(gjob))


@router.get("/assistant/history")
def chat_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    msgs = db.query(ChatMessage).filter(ChatMessage.user_id == user.id).order_by(ChatMessage.id.asc()).all()
    if not msgs:
        prof_row = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
        if prof_row:
            priv_jobs = [private_job_to_dict(j) for j in db.query(PrivateJob).all()]
            govt_jobs = [govt_job_to_dict(g) for g in db.query(GovtJob).all()]
            greeting, _ = generate_assistant_reply(profile_to_dict(prof_row), "hi", priv_jobs, govt_jobs)
            bot_msg = ChatMessage(user_id=user.id, me=False, t=greeting)
            db.add(bot_msg)
            db.commit()
            db.refresh(bot_msg)
            msgs = [bot_msg]
    return {"messages": [{"me": 1 if m.me else 0, "t": m.t} for m in msgs]}


@router.post("/assistant/chat")
def chat_send(
    payload: ChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_row = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    profile = profile_to_dict(prof_row) if prof_row else None
    priv_jobs = [private_job_to_dict(j) for j in db.query(PrivateJob).all()]
    govt_jobs = [govt_job_to_dict(g) for g in db.query(GovtJob).all()]

    ai_reply = ai_service.run_chat(db, user, payload.message, assistant_context(profile, priv_jobs, govt_jobs)) if profile else None
    reply, engine = ai_reply if ai_reply else generate_assistant_reply(profile, payload.message, priv_jobs, govt_jobs)
    user_msg = ChatMessage(user_id=user.id, me=True, t=payload.message.strip())
    bot_msg = ChatMessage(user_id=user.id, me=False, t=reply)
    db.add(user_msg)
    db.add(bot_msg)
    db.commit()

    msgs = db.query(ChatMessage).filter(ChatMessage.user_id == user.id).order_by(ChatMessage.id.asc()).all()
    return {
        "reply": reply,
        "engine": engine,
        "messages": [{"me": 1 if m.me else 0, "t": m.t} for m in msgs],
    }


@router.delete("/assistant/history")
def clear_chat(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.query(ChatMessage).filter(ChatMessage.user_id == user.id).delete()
    db.commit()
    return {"cleared": True}
