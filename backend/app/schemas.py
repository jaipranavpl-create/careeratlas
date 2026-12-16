from typing import Any, List, Optional
from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=180)
    password: str = Field(min_length=6, max_length=128)
    role: str = Field(default="candidate", pattern="^(candidate|recruiter|admin)$")


class LoginRequest(BaseModel):
    email: str
    password: str


class DemoLoginRequest(BaseModel):
    role: str = Field(pattern="^(candidate|recruiter|admin)$")


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ResumeTextRequest(BaseModel):
    text: str = Field(min_length=20)


class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    skills: Optional[List[str]] = None
    degrees: Optional[List[str]] = None
    years: Optional[float] = Field(default=None, ge=0, le=60)
    age: Optional[int] = Field(default=None, ge=14, le=80)
    category: Optional[str] = None
    pwd: Optional[bool] = None
    resume_text: Optional[str] = None


class PrivateJobCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    companyName: str = Field(min_length=1, max_length=160)
    dept: str = "General"
    location: str = "India"
    level: int = Field(default=1, ge=0, le=6)
    minExp: float = Field(default=0.0, ge=0)
    salary: List[float] = Field(default_factory=lambda: [5, 10], min_length=2, max_length=2)
    skills: List[str] = Field(min_length=1)
    degrees: List[str] = Field(default_factory=list)
    desc: str = ""
    openings: int = Field(default=1, ge=1)
    type: str = "Full-time"


class GovtQualSchema(BaseModel):
    min: float = 3.0
    any: Optional[List[str]] = None
    text: str = "Any graduate"


class GovtJobCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=240)
    org: str = Field(min_length=1, max_length=160)
    posts: List[str] = Field(default_factory=list)
    sector: str = "Central Govt"
    qual: GovtQualSchema
    needAll: bool = False
    age: List[int] = Field(default_factory=lambda: [18, 30], min_length=2, max_length=2)
    noRelax: bool = False
    skills: List[str] = Field(default_factory=list)
    pay: str = "Level 4"
    vac: int = Field(default=100, ge=0)


class GovtJobUpdateRequest(BaseModel):
    name: Optional[str] = None
    org: Optional[str] = None
    posts: Optional[List[str]] = None
    sector: Optional[str] = None
    qual: Optional[GovtQualSchema] = None
    needAll: Optional[bool] = None
    age: Optional[List[int]] = None
    noRelax: Optional[bool] = None
    skills: Optional[List[str]] = None
    pay: Optional[str] = None
    vac: Optional[int] = None


class AtsRequest(BaseModel):
    text: Optional[str] = None
    role: Optional[str] = None


class ApplicationCreateRequest(BaseModel):
    kind: str = Field(pattern="^(private|govt)$")
    jobId: str
    score: Optional[int] = None


class ApplicationStatusUpdateRequest(BaseModel):
    status: str = Field(pattern="^(Applied|Under Review|Shortlisted|Interview|Offer|Rejected)$")


class RecruiterStatusUpdateRequest(BaseModel):
    status: str = Field(pattern="^(New|Shortlisted|Interview|Offer|Rejected)$")


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class ApiStatus(BaseModel):
    status: str
    details: Any = None
