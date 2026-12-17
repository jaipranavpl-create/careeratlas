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


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=180)


class ResetPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=180)
    reset_code: str = Field(min_length=4, max_length=64)
    new_password: str = Field(min_length=6, max_length=128)


class AccountUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    email: Optional[str] = Field(default=None, min_length=3, max_length=180)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=6, max_length=128)


class UserSettingsUpdateRequest(BaseModel):
    theme: Optional[str] = Field(default=None, pattern="^(light|dark)$")
    email_notifications: Optional[bool] = None
    job_alerts: Optional[bool] = None
    application_updates: Optional[bool] = None
    profile_visible: Optional[bool] = None
    allow_recruiter_contact: Optional[bool] = None
    ai_consent: Optional[bool] = None


class AIRoleRequest(BaseModel):
    role: Optional[str] = Field(default=None, max_length=120)
    job_id: Optional[str] = Field(default=None, max_length=64)


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: str
    is_active: bool = True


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


class PrivateJobUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    companyName: Optional[str] = Field(default=None, min_length=1, max_length=160)
    dept: Optional[str] = None
    location: Optional[str] = None
    level: Optional[int] = Field(default=None, ge=0, le=6)
    minExp: Optional[float] = Field(default=None, ge=0)
    salary: Optional[List[float]] = Field(default=None, min_length=2, max_length=2)
    skills: Optional[List[str]] = None
    degrees: Optional[List[str]] = None
    desc: Optional[str] = None
    openings: Optional[int] = Field(default=None, ge=1)
    type: Optional[str] = None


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


class CandidateCompareRequest(BaseModel):
    profileIds: List[int] = Field(min_length=2, max_length=4)


class AdminUserUpdateRequest(BaseModel):
    role: Optional[str] = Field(default=None, pattern="^(candidate|recruiter|admin)$")
    is_active: Optional[bool] = None


class CatalogDegreeCreateRequest(BaseModel):
    id: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=200)
    level: float = Field(default=3.0, ge=1.0, le=5.0)
    group: str = "General"
    categoryBucket: str = "ug"


class CatalogSkillCreateRequest(BaseModel):
    id: str = Field(min_length=1, max_length=80)
    synonyms: List[str] = Field(default_factory=list)
    category: str = "Technical"


class EligibilityRuleUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    value: Any = None


class DataSourceCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    sector: str = "Government"
    url: str = ""
    syncMode: str = "Admin Curated"
    status: str = "Active"


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class ApiStatus(BaseModel):
    status: str
    details: Any = None
