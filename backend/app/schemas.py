import re
from typing import Annotated, Any, List, Optional

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator, model_validator

# Pragmatic address check (no extra dependency): one @, no spaces, a dot in the domain
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+'-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,24}$")


def _email(v: str) -> str:
    v = (v or "").strip().lower()
    if not _EMAIL_RE.match(v) or len(v) > 180:
        raise ValueError("Enter a valid e-mail address")
    return v


normalize_email = _email  # for addresses that do not arrive in a request body (OAuth)
Email = Annotated[str, AfterValidator(_email)]
Skill = Annotated[str, Field(min_length=1, max_length=60)]
DegreeId = Annotated[str, Field(min_length=1, max_length=64)]
ShortText = Annotated[str, Field(max_length=200)]


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: Email
    password: str = Field(min_length=8, max_length=128)
    # Admin accounts are never self-service: create them with scripts/create_admin.py
    role: str = Field(default="candidate", pattern="^(candidate|recruiter)$")


class LoginRequest(BaseModel):
    email: str = Field(max_length=180)
    password: str = Field(max_length=128)


class OAuthStartRequest(BaseModel):
    # used only when the sign-in creates a new account; admin is never self-service
    role: str = Field(default="candidate", pattern="^(candidate|recruiter)$")


class DemoLoginRequest(BaseModel):
    role: str = Field(pattern="^(candidate|recruiter|admin)$")


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=180)


class ResetPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=180)
    reset_code: str = Field(min_length=4, max_length=64)
    new_password: str = Field(min_length=8, max_length=128)


class VerifyEmailRequest(BaseModel):
    code: str = Field(min_length=4, max_length=64)


class AccountUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    email: Optional[Email] = None
    # Required only when the e-mail address changes (re-authentication)
    current_password: Optional[str] = Field(default=None, max_length=128)


class DeleteAccountRequest(BaseModel):
    # may be empty only for accounts without a password (Google/GitHub sign-up)
    current_password: str = Field(default="", max_length=128)
    confirm: str = Field(pattern="^DELETE$")


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(default="", max_length=128)  # empty: see DeleteAccountRequest
    new_password: str = Field(min_length=8, max_length=128)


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
    email_verified: bool = False
    has_password: bool = True


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ResumeTextRequest(BaseModel):
    text: str = Field(min_length=20, max_length=100_000)


class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, max_length=120)
    email: Optional[str] = Field(default=None, max_length=180)
    phone: Optional[str] = Field(default=None, max_length=40)
    skills: Optional[List[Skill]] = Field(default=None, max_length=150)
    degrees: Optional[List[DegreeId]] = Field(default=None, max_length=20)
    pursuing: Optional[List[DegreeId]] = Field(default=None, max_length=20)  # those of `degrees` still being studied
    years: Optional[float] = Field(default=None, ge=0, le=60)
    age: Optional[int] = Field(default=None, ge=14, le=80)
    category: Optional[str] = Field(default=None, pattern="^(General|OBC|SC|ST|EWS)$")
    pwd: Optional[bool] = None
    resume_text: Optional[str] = Field(default=None, max_length=100_000)

    @field_validator("name")
    @classmethod
    def _check_name(cls, v):
        if v is not None and not v.strip():
            raise ValueError("Enter your name")
        return v

    @field_validator("email")
    @classmethod
    def _check_email(cls, v):
        return _email(v) if v and v.strip() else v

    @field_validator("phone")
    @classmethod
    def _check_phone(cls, v):
        if v and v.strip() and (not re.fullmatch(r"[\d\s()+./-]+", v) or not 7 <= len(re.sub(r"\D", "", v)) <= 15):
            raise ValueError("Enter a valid phone number")
        return v


def _salary_ok(v):
    if v is not None and (v[0] < 0 or v[1] < 0 or v[0] > v[1]):
        raise ValueError("salary must be [min, max] with 0 <= min <= max")
    return v


class PrivateJobCreateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)  # a title of spaces is an empty title

    title: str = Field(min_length=2, max_length=200)
    companyName: str = Field(min_length=1, max_length=160)
    dept: str = Field(default="General", max_length=100)
    location: str = Field(default="India", max_length=120)
    level: int = Field(default=1, ge=0, le=6)
    minExp: float = Field(default=0.0, ge=0, le=50)
    salary: List[float] = Field(default_factory=lambda: [5, 10], min_length=2, max_length=2)
    skills: List[Skill] = Field(min_length=1, max_length=40)
    # nice-to-have skills: a small bonus when present, never a penalty when missing
    preferredSkills: List[Skill] = Field(default_factory=list, max_length=20)
    degrees: List[DegreeId] = Field(default_factory=list, max_length=40)
    desc: str = Field(default="", max_length=10_000)
    openings: int = Field(default=1, ge=1, le=10_000)
    type: str = Field(default="Full-time", max_length=40)

    @model_validator(mode="after")
    def _check(self):
        _salary_ok(self.salary)
        return self


class PrivateJobUpdateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)  # a title of spaces is an empty title

    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    companyName: Optional[str] = Field(default=None, min_length=1, max_length=160)
    dept: Optional[str] = Field(default=None, max_length=100)
    location: Optional[str] = Field(default=None, max_length=120)
    level: Optional[int] = Field(default=None, ge=0, le=6)
    minExp: Optional[float] = Field(default=None, ge=0, le=50)
    salary: Optional[List[float]] = Field(default=None, min_length=2, max_length=2)
    skills: Optional[List[Skill]] = Field(default=None, min_length=1, max_length=40)
    preferredSkills: Optional[List[Skill]] = Field(default=None, max_length=20)
    degrees: Optional[List[DegreeId]] = Field(default=None, max_length=40)
    desc: Optional[str] = Field(default=None, max_length=10_000)
    openings: Optional[int] = Field(default=None, ge=1, le=10_000)
    type: Optional[str] = Field(default=None, max_length=40)

    @model_validator(mode="after")
    def _check(self):
        _salary_ok(self.salary)
        return self


class GovtQualSchema(BaseModel):
    min: float = Field(default=3.0, ge=0, le=5)
    any: Optional[List[DegreeId]] = Field(default=None, max_length=60)
    text: str = Field(default="Any graduate", max_length=240)


def _age_ok(v):
    if v is not None and not (14 <= v[0] <= v[1] <= 70):
        raise ValueError("age must be [min, max] with 14 <= min <= max <= 70")
    return v


class GovtJobCreateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)  # a title of spaces is an empty title

    name: str = Field(min_length=2, max_length=240)
    org: str = Field(min_length=1, max_length=160)
    posts: List[ShortText] = Field(default_factory=list, max_length=50)
    sector: str = Field(default="Central Govt", max_length=100)
    qual: GovtQualSchema
    needAll: bool = False
    age: List[int] = Field(default_factory=lambda: [18, 30], min_length=2, max_length=2)
    noRelax: bool = False
    skills: List[Skill] = Field(default_factory=list, max_length=40)
    pay: str = Field(default="Level 4", max_length=120)
    vac: int = Field(default=100, ge=0)

    @model_validator(mode="after")
    def _check(self):
        _age_ok(self.age)
        return self


class GovtJobUpdateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)  # a title of spaces is an empty title

    name: Optional[str] = Field(default=None, min_length=2, max_length=240)
    org: Optional[str] = Field(default=None, min_length=1, max_length=160)
    posts: Optional[List[ShortText]] = Field(default=None, max_length=50)
    sector: Optional[str] = Field(default=None, max_length=100)
    qual: Optional[GovtQualSchema] = None
    needAll: Optional[bool] = None
    age: Optional[List[int]] = Field(default=None, min_length=2, max_length=2)
    noRelax: Optional[bool] = None
    skills: Optional[List[Skill]] = Field(default=None, max_length=40)
    pay: Optional[str] = Field(default=None, max_length=120)
    vac: Optional[int] = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _check(self):
        _age_ok(self.age)
        return self


class AtsRequest(BaseModel):
    text: Optional[str] = Field(default=None, max_length=100_000)
    role: Optional[str] = Field(default=None, max_length=120)


class ApplicationCreateRequest(BaseModel):
    kind: str = Field(pattern="^(private|govt)$")
    jobId: str = Field(min_length=1, max_length=64)
    # Accepted for backward compatibility with older clients but IGNORED: the score is always
    # computed on the server so a candidate cannot inflate it for recruiters.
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
    id: str = Field(min_length=2, max_length=64, pattern=r"^[A-Za-z0-9_.+-]+$")
    name: str = Field(min_length=2, max_length=200)
    level: float = Field(default=3.0, ge=1.0, le=5.0)
    group: str = "General"
    categoryBucket: str = "ug"


class CatalogSkillCreateRequest(BaseModel):
    id: str = Field(min_length=1, max_length=80)
    synonyms: List[Skill] = Field(default_factory=list, max_length=30)
    category: str = Field(default="Technical", max_length=80)


class EligibilityRuleUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    value: Any = None


class DataSourceCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    sector: str = Field(default="Government", max_length=64)
    url: str = Field(default="", max_length=300, pattern=r"^(|https?://\S+|internal://\S+)$")
    syncMode: str = Field(default="Admin Curated", max_length=64)
    status: str = Field(default="Active", max_length=32)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class ApiStatus(BaseModel):
    status: str
    details: Any = None
