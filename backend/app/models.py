from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import relationship

from .database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    # never reuse a deleted user's id on SQLite (PostgreSQL sequences never do)
    __table_args__ = {"sqlite_autoincrement": True}

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(180), unique=True, index=True, nullable=False)
    password_hash = Column(String(256), nullable=False)
    role = Column(String(24), nullable=False, default="candidate")  # candidate | recruiter | admin
    is_active = Column(Boolean, default=True, nullable=False)
    # Incremented on logout, password change/reset and account changes: every token carrying an
    # older value is rejected, so stolen or old tokens stop working
    token_version = Column(Integer, default=0, nullable=False, server_default="0")
    email_verified = Column(Boolean, default=False, nullable=False, server_default=text("false"))
    email_verified_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    profile = relationship("CandidateProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    applications = relationship("Application", back_populates="user", cascade="all, delete-orphan")
    chat_messages = relationship("ChatMessage", back_populates="user", cascade="all, delete-orphan")
    preferences = relationship("UserPreference", back_populates="user", uselist=False, cascade="all, delete-orphan")
    oauth_identities = relationship("OAuthIdentity", back_populates="user", cascade="all, delete-orphan")


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    theme = Column(String(16), default="light", nullable=False)
    email_notifications = Column(Boolean, default=True, nullable=False)
    job_alerts = Column(Boolean, default=True, nullable=False)
    application_updates = Column(Boolean, default=True, nullable=False)
    # Private by default: a candidate is discoverable by recruiters only after opting in
    # (profile_visible=True with a recorded discoverable_at). Applicants are always visible to
    # the owner of the job they applied to, and only to that recruiter.
    profile_visible = Column(Boolean, default=False, nullable=False)
    discoverable_at = Column(DateTime(timezone=True), nullable=True)
    allow_recruiter_contact = Column(Boolean, default=False, nullable=False)
    # Explicit opt-in before any resume/profile content is sent to an external AI provider
    ai_consent = Column(Boolean, default=False, nullable=False)
    ai_consent_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="preferences")


class CandidateProfile(Base):
    __tablename__ = "candidate_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=True)
    is_pool = Column(Boolean, default=False, nullable=False)
    resume_text = Column(Text, default="", nullable=False)
    name = Column(String(120), default="Candidate", nullable=False)
    email = Column(String(180), default="", nullable=False)
    phone = Column(String(40), default="", nullable=False)
    skills_json = Column(Text, default="[]", nullable=False)
    degrees_json = Column(Text, default="[]", nullable=False)
    level = Column(Float, default=0.0, nullable=False)
    years = Column(Float, default=0.0, nullable=False)
    age = Column(Integer, nullable=True)
    category = Column(String(24), default="General", nullable=False)
    pwd = Column(Boolean, default=False, nullable=False)
    exec_flag = Column(Boolean, default=False, nullable=False)
    words = Column(Integer, default=0, nullable=False)
    details_json = Column(Text, default="{}", nullable=False)
    # Original uploaded file in object storage (never on Render's ephemeral disk in production)
    resume_file_key = Column(String(200), nullable=True)
    resume_file_name = Column(String(200), nullable=True)
    resume_file_type = Column(String(8), nullable=True)
    resume_file_size = Column(Integer, nullable=True)
    # sha256 of the last uploaded file, used to detect re-uploads of the same file
    resume_sha256 = Column(String(64), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="profile")


class PrivateJob(Base):
    __tablename__ = "private_jobs"

    id = Column(String(64), primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    company = Column(String(100), nullable=False)
    company_name = Column(String(160), nullable=False)
    company_color = Column(String(32), default="#172C49", nullable=False)
    level = Column(Integer, default=1, nullable=False)
    min_exp = Column(Float, default=0.0, nullable=False)
    degrees_json = Column(Text, default="[]", nullable=False)
    skills_json = Column(Text, default="[]", nullable=False)
    # Nice-to-have skills: add a small bonus when present, never lower the score when missing
    preferred_skills_json = Column(Text, default="[]", nullable=False)
    salary_min = Column(Float, default=0.0, nullable=False)
    salary_max = Column(Float, default=0.0, nullable=False)
    dept = Column(String(100), default="General", nullable=False)
    location = Column(String(120), default="India", nullable=False)
    job_type = Column(String(40), default="Full-time", nullable=False)
    posted_days = Column(Integer, default=0, nullable=False)
    openings = Column(Integer, default=1, nullable=False)
    description = Column(Text, default="", nullable=False)
    custom = Column(Boolean, default=False, nullable=False)
    recruiter_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class GovtJob(Base):
    __tablename__ = "govt_jobs"

    id = Column(String(64), primary_key=True, index=True)
    name = Column(String(240), nullable=False)
    org = Column(String(160), nullable=False)
    posts_json = Column(Text, default="[]", nullable=False)
    qual_min = Column(Float, default=3.0, nullable=False)
    qual_any_json = Column(Text, nullable=True)
    qual_text = Column(String(240), default="Any graduate", nullable=False)
    need_all = Column(Boolean, default=False, nullable=False)
    age_min = Column(Integer, default=18, nullable=False)
    age_max = Column(Integer, default=30, nullable=False)
    no_relax = Column(Boolean, default=False, nullable=False)
    skills_json = Column(Text, default="[]", nullable=False)
    pay = Column(String(120), default="", nullable=False)
    sector = Column(String(100), default="Central Govt", nullable=False)
    vac = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_user_job_app"),)

    id = Column(String(64), primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    kind = Column(String(16), nullable=False)  # private | govt
    job_id = Column(String(64), nullable=False, index=True)
    title = Column(String(240), nullable=False)
    company = Column(String(160), nullable=False)
    score = Column(Integer, default=0, nullable=False)
    applied_date = Column(String(32), nullable=False)
    status = Column(String(32), default="Applied", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="applications")


class RecruiterCandidateStatus(Base):
    __tablename__ = "recruiter_candidate_statuses"
    __table_args__ = (UniqueConstraint("job_id", "candidate_profile_id", name="uq_job_candidate_status"),)

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(String(64), nullable=False, index=True)
    candidate_profile_id = Column(Integer, ForeignKey("candidate_profiles.id"), nullable=False, index=True)
    status = Column(String(32), default="New", nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    me = Column(Boolean, default=True, nullable=False)
    t = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    user = relationship("User", back_populates="chat_messages")


class CatalogDegree(Base):
    __tablename__ = "catalog_degrees"

    id = Column(String(64), primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    level = Column(Float, default=3.0, nullable=False)
    group_name = Column(String(100), default="General", nullable=False)
    category_bucket = Column(String(48), default="ug", nullable=False)
    active = Column(Boolean, default=True, nullable=False)


class CatalogSkill(Base):
    __tablename__ = "catalog_skills"

    id = Column(String(80), primary_key=True, index=True)
    synonyms_json = Column(Text, default="[]", nullable=False)
    category = Column(String(80), default="Core", nullable=False)
    active = Column(Boolean, default=True, nullable=False)


class EligibilityRule(Base):
    __tablename__ = "eligibility_rules"

    rule_key = Column(String(64), primary_key=True, index=True)
    name = Column(String(160), nullable=False)
    description = Column(Text, default="", nullable=False)
    value_json = Column(Text, default="{}", nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class DataSource(Base):
    __tablename__ = "data_sources"

    id = Column(String(64), primary_key=True, index=True)
    name = Column(String(180), nullable=False)
    sector = Column(String(64), default="Government", nullable=False)
    url = Column(String(300), default="", nullable=False)
    sync_mode = Column(String(64), default="Admin Curated", nullable=False)
    status = Column(String(32), default="Active", nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AIUsage(Base):
    """One row per external AI call attempt (no prompt or response content is stored)."""
    __tablename__ = "ai_usage"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    feature = Column(String(48), nullable=False)
    provider = Column(String(24), nullable=False)
    model = Column(String(80), default="", nullable=False)
    status = Column(String(24), nullable=False)  # ok | invalid_output | error | rate_limited | timeout
    input_tokens = Column(Integer, default=0, nullable=False)
    output_tokens = Column(Integer, default=0, nullable=False)
    cost_usd = Column(Float, nullable=True)
    latency_ms = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class AuthCode(Base):
    """One-time codes for password reset and e-mail verification. Only a keyed hash is stored."""
    __tablename__ = "auth_codes"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    purpose = Column(String(24), nullable=False)  # password_reset | verify_email | oauth_ticket
    code_hash = Column(String(64), nullable=False)
    attempts_left = Column(Integer, default=5, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class OAuthIdentity(Base):
    """A Google/GitHub account that may sign in to a user. `subject` is the provider's stable user
    id; `email` is only informational. Provider tokens are never stored."""
    __tablename__ = "oauth_identities"
    __table_args__ = (
        UniqueConstraint("provider", "subject", name="uq_oauth_provider_subject"),
        UniqueConstraint("user_id", "provider", name="uq_oauth_user_provider"),
    )

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    provider = Column(String(16), nullable=False)  # google | github
    subject = Column(String(255), nullable=False)
    email = Column(String(320), nullable=False)
    avatar_url = Column(String(500), nullable=False, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_login_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="oauth_identities")


class Notification(Base):
    """In-app notification (also e-mailed when the user's preferences allow it)."""
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = Column(String(40), nullable=False)
    title = Column(String(200), nullable=False)
    body = Column(Text, default="", nullable=False)
    link = Column(String(200), default="", nullable=False)
    read_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class AdminAuditLog(Base):
    """Who changed what in the admin console. Details hold ids and field names, never personal
    data or secrets. Kept when the acting admin is deleted (actor_id becomes NULL)."""
    __tablename__ = "admin_audit_log"

    id = Column(Integer, primary_key=True)
    actor_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action = Column(String(64), nullable=False, index=True)
    target_type = Column(String(32), nullable=False)
    target_id = Column(String(64), default="", nullable=False)
    detail_json = Column(Text, default="{}", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class EmailEvent(Base):
    """Delivery record of one transactional e-mail. No body, code or full address is stored.
    status: accepted (provider took it) | delivered | delayed | bounced | complained | rejected
            | failed (our request failed) | logged (console backend) | disabled (no backend)
    'accepted' is NOT 'delivered': only a provider webhook can confirm delivery."""
    __tablename__ = "email_events"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    kind = Column(String(32), nullable=False)                 # verify_email | password_reset | ...
    recipient_masked = Column(String(120), nullable=False)    # a***@example.com
    backend = Column(String(16), nullable=False)
    provider_message_id = Column(String(80), nullable=True, index=True)
    status = Column(String(16), nullable=False, index=True)
    error = Column(String(160), default="", nullable=False)
    attempts = Column(Integer, default=1, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


def ensure_sqlite_columns(engine) -> None:
    """Safely add new columns to existing SQLite databases without losing existing records."""
    if not str(engine.url).startswith("sqlite"):
        return
    with engine.begin() as conn:
        cols = {row[1] for row in conn.execute(text("PRAGMA table_info(users)")).fetchall()}
        if cols and "is_active" not in cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT 1"))
        pcols = {row[1] for row in conn.execute(text("PRAGMA table_info(candidate_profiles)")).fetchall()}
        ucols = cols
        if ucols and "token_version" not in ucols:
            conn.execute(text("ALTER TABLE users ADD COLUMN token_version INTEGER NOT NULL DEFAULT 0"))
        if ucols and "email_verified" not in ucols:
            conn.execute(text("ALTER TABLE users ADD COLUMN email_verified BOOLEAN NOT NULL DEFAULT 0"))
        if ucols and "email_verified_at" not in ucols:
            conn.execute(text("ALTER TABLE users ADD COLUMN email_verified_at DATETIME"))
        if pcols and "details_json" not in pcols:
            conn.execute(text("ALTER TABLE candidate_profiles ADD COLUMN details_json TEXT NOT NULL DEFAULT '{}'"))
        for col, ddl in (("resume_file_key", "VARCHAR(200)"), ("resume_file_name", "VARCHAR(200)"),
                         ("resume_file_type", "VARCHAR(8)"), ("resume_file_size", "INTEGER"),
                         ("resume_sha256", "VARCHAR(64)")):
            if pcols and col not in pcols:
                conn.execute(text(f"ALTER TABLE candidate_profiles ADD COLUMN {col} {ddl}"))
        jcols = {row[1] for row in conn.execute(text("PRAGMA table_info(private_jobs)")).fetchall()}
        if jcols and "preferred_skills_json" not in jcols:
            conn.execute(text("ALTER TABLE private_jobs ADD COLUMN preferred_skills_json TEXT NOT NULL DEFAULT '[]'"))
        prcols = {row[1] for row in conn.execute(text("PRAGMA table_info(user_preferences)")).fetchall()}
        if prcols and "ai_consent" not in prcols:
            conn.execute(text("ALTER TABLE user_preferences ADD COLUMN ai_consent BOOLEAN NOT NULL DEFAULT 0"))
        if prcols and "ai_consent_at" not in prcols:
            conn.execute(text("ALTER TABLE user_preferences ADD COLUMN ai_consent_at DATETIME"))
        if prcols and "discoverable_at" not in prcols:
            # Existing rows get NULL: nobody is discoverable until they opt in again
            conn.execute(text("ALTER TABLE user_preferences ADD COLUMN discoverable_at DATETIME"))


# ---------------------------------------------------------------------------------------------
# Education-to-career knowledge base (kb_*). Loaded from backend/data/kb by services/kb_import.
# Every factual row carries verification_status; admin_status (if set) overrides it and is never
# touched by re-imports. Allowed statuses: official | multi_source | secondary | unverified |
# outdated | conflicting | rejected.
# ---------------------------------------------------------------------------------------------

class KBSource(Base):
    __tablename__ = "kb_sources"

    id = Column(String(64), primary_key=True)
    organisation = Column(String(200), nullable=False)
    title = Column(String(400), nullable=False)
    url = Column(String(500), default="", nullable=False)
    source_type = Column(String(20), nullable=False)  # official | secondary | internal
    publication_date = Column(String(10), nullable=True)
    accessed_date = Column(String(10), nullable=False)
    content_sha256_prefix = Column(String(64), nullable=True)
    notes = Column(Text, default="", nullable=False)


class KBQualification(Base):
    __tablename__ = "kb_qualifications"

    id = Column(String(64), primary_key=True)
    name = Column(String(240), nullable=False)
    short_name = Column(String(80), nullable=True)
    level = Column(String(24), nullable=False, index=True)  # school | higher_secondary | iti | diploma | ug | pg | doctorate | professional | certificate
    rank = Column(Integer, nullable=True)
    category = Column(String(80), nullable=False, index=True)
    parent_id = Column(String(64), ForeignKey("kb_qualifications.id"), nullable=True, index=True)
    duration_text = Column(String(80), nullable=True)
    entry_requirement = Column(String(300), nullable=True)
    nsqf_level = Column(Float, nullable=True)
    sector = Column(String(120), nullable=True)
    trade_type = Column(String(40), nullable=True)
    awarding_body = Column(String(200), nullable=True)
    aliases_json = Column(Text, default="[]", nullable=False)
    notes = Column(Text, default="", nullable=False)
    verification_status = Column(String(20), nullable=False, index=True)
    admin_status = Column(String(20), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class KBSpecialisation(Base):
    __tablename__ = "kb_specialisations"

    id = Column(String(120), primary_key=True)
    qualification_id = Column(String(64), ForeignKey("kb_qualifications.id"), nullable=False, index=True)
    name = Column(String(160), nullable=False)
    field = Column(String(80), nullable=True)
    legacy_degree_id = Column(String(64), ForeignKey("kb_qualifications.id"), nullable=True)
    verification_status = Column(String(20), nullable=False)
    admin_status = Column(String(20), nullable=True)


class KBPathway(Base):
    __tablename__ = "kb_pathways"
    __table_args__ = (UniqueConstraint("from_id", "to_id", "kind", name="uq_kb_pathway"),)

    id = Column(Integer, primary_key=True)
    from_id = Column(String(64), ForeignKey("kb_qualifications.id"), nullable=False, index=True)
    to_id = Column(String(64), ForeignKey("kb_qualifications.id"), nullable=False, index=True)
    kind = Column(String(24), nullable=False)  # next_study | lateral_entry
    condition_text = Column(Text, default="", nullable=False)
    verification_status = Column(String(20), nullable=False)


class KBSkill(Base):
    __tablename__ = "kb_skills"

    id = Column(String(80), primary_key=True)
    name = Column(String(120), nullable=False)
    category = Column(String(60), nullable=False, index=True)
    verification_status = Column(String(20), nullable=False)


class KBSkillAlias(Base):
    __tablename__ = "kb_skill_aliases"

    alias = Column(String(120), primary_key=True)
    skill_id = Column(String(80), ForeignKey("kb_skills.id"), nullable=False, index=True)


class KBOccupation(Base):
    __tablename__ = "kb_occupations"

    id = Column(String(120), primary_key=True)
    title = Column(String(200), nullable=False, index=True)
    sector = Column(String(24), nullable=False, index=True)  # private
    industry = Column(String(100), nullable=False, index=True)
    seniority = Column(String(60), nullable=True)
    min_experience = Column(Float, nullable=True)
    description = Column(Text, default="", nullable=False)
    salary_text = Column(String(120), default="Not verified", nullable=False)
    notes = Column(Text, default="", nullable=False)
    verification_status = Column(String(20), nullable=False, index=True)
    admin_status = Column(String(20), nullable=True)


class KBOccupationQualification(Base):
    __tablename__ = "kb_occupation_qualifications"

    occupation_id = Column(String(120), ForeignKey("kb_occupations.id", ondelete="CASCADE"), primary_key=True)
    qualification_id = Column(String(64), ForeignKey("kb_qualifications.id"), primary_key=True, index=True)
    relation = Column(String(24), nullable=False)  # mandatory | accepted | commonly_preferred | substitutable


class KBOccupationSkill(Base):
    __tablename__ = "kb_occupation_skills"

    occupation_id = Column(String(120), ForeignKey("kb_occupations.id", ondelete="CASCADE"), primary_key=True)
    skill_id = Column(String(80), ForeignKey("kb_skills.id"), primary_key=True, index=True)


class KBRecruitment(Base):
    __tablename__ = "kb_recruitments"

    id = Column(String(64), primary_key=True)
    title = Column(String(300), nullable=False)
    organisation = Column(String(200), nullable=False, index=True)
    recruiting_for = Column(String(300), nullable=True)
    level = Column(String(16), nullable=False, index=True)  # central | state | bank | psu
    state = Column(String(60), nullable=True, index=True)
    exam_name = Column(String(200), nullable=True)
    category_number = Column(String(40), nullable=True)
    notification_kind = Column(String(120), nullable=True)
    restricted_to = Column(Text, nullable=True)
    pay_text = Column(String(160), nullable=True)
    age_min = Column(Integer, nullable=True)
    age_max = Column(Integer, nullable=True)
    age_text = Column(Text, nullable=True)
    qualification_text = Column(Text, nullable=True)
    min_rank = Column(Integer, nullable=True)
    max_rank = Column(Integer, nullable=True)
    last_date = Column(String(10), nullable=True, index=True)
    cycle = Column(String(20), nullable=True)
    official_portal = Column(String(300), nullable=True)
    notes = Column(Text, default="", nullable=False)
    verification_status = Column(String(20), nullable=False, index=True)
    admin_status = Column(String(20), nullable=True)


class KBRecruitmentQualification(Base):
    __tablename__ = "kb_recruitment_qualifications"

    recruitment_id = Column(String(64), ForeignKey("kb_recruitments.id", ondelete="CASCADE"), primary_key=True)
    qualification_id = Column(String(64), ForeignKey("kb_qualifications.id"), primary_key=True, index=True)


class KBRecruitmentRequirement(Base):
    __tablename__ = "kb_recruitment_requirements"

    id = Column(Integer, primary_key=True)
    recruitment_id = Column(String(64), ForeignKey("kb_recruitments.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = Column(String(24), nullable=False)  # certificate | licence | experience | language | subject | physical | nationality | degree | other
    text = Column(Text, nullable=False)
    ref = Column(String(64), nullable=True)  # qualification id for certificate/licence
    years = Column(Float, nullable=True)


class KBCountry(Base):
    __tablename__ = "kb_countries"

    code = Column(String(2), primary_key=True)
    name = Column(String(80), nullable=False)
    links_json = Column(Text, default="[]", nullable=False)
    notes = Column(Text, default="", nullable=False)
    verification_status = Column(String(20), nullable=False)


class KBInternationalPathway(Base):
    __tablename__ = "kb_international_pathways"

    id = Column(String(64), primary_key=True)
    country_code = Column(String(2), ForeignKey("kb_countries.code"), nullable=False, index=True)
    occupation = Column(String(200), nullable=False)
    regulator_json = Column(Text, default="{}", nullable=False)
    qualification_ids_json = Column(Text, default="[]", nullable=False)
    notes = Column(Text, default="", nullable=False)
    verification_status = Column(String(20), nullable=False)


class KBRecordSource(Base):
    """Evidence: which source supports which field of which record (with a short excerpt)."""
    __tablename__ = "kb_record_sources"
    __table_args__ = (UniqueConstraint("entity_type", "entity_id", "source_id", "field", name="uq_kb_record_source"),)

    id = Column(Integer, primary_key=True)
    entity_type = Column(String(24), nullable=False)
    entity_id = Column(String(120), nullable=False)
    source_id = Column(String(64), ForeignKey("kb_sources.id"), nullable=False, index=True)
    field = Column(String(40), default="record", nullable=False)
    excerpt = Column(Text, default="", nullable=False)


class KBDatasetVersion(Base):
    __tablename__ = "kb_dataset_versions"

    id = Column(Integer, primary_key=True)
    checksum = Column(String(64), nullable=False, index=True)
    counts_json = Column(Text, default="{}", nullable=False)
    rejected_json = Column(Text, default="[]", nullable=False)
    imported_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class KBAuditLog(Base):
    __tablename__ = "kb_audit_log"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    entity_type = Column(String(24), nullable=False)
    entity_id = Column(String(120), nullable=False)
    action = Column(String(40), nullable=False)
    detail = Column(Text, default="", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
