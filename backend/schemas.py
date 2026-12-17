"""Request and response bodies of the profile API. Field names match the saved profile JSON."""

from typing import Annotated, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

ShortText = Annotated[str, Field(max_length=300)]
LongText = Annotated[str, Field(max_length=5000)]
Rating = Annotated[int, Field(ge=0, le=4)]


class Strict(BaseModel):
    # Unknown fields are refused rather than silently dropped, so a typo in the form is noticed.
    model_config = ConfigDict(extra="forbid")


class Task(Strict):
    id: ShortText
    text: LongText


class Language(Strict):
    language: ShortText = ""
    other: ShortText = ""
    level: ShortText = ""
    preferred: bool = False
    fromCv: bool = False


class Skill(Strict):
    label: ShortText
    origin: Literal["cv", "added", "custom"]


class TargetOccupation(Strict):
    label: ShortText
    custom: bool = False


class ProfileIn(Strict):
    """A profile as the form submits it. The server assigns profileId and submittedAt."""

    profileId: Optional[ShortText] = Field(default=None, description="Ignored: the server assigns the ID.")
    consent: bool
    hrView: bool = False
    cvName: ShortText = ""
    skipCv: bool = False
    area: ShortText = ""
    occupationId: ShortText = ""
    occupation: ShortText = ""
    occupationOther: ShortText = ""
    tasks: Annotated[List[Task], Field(max_length=500)] = []
    jobTitle: ShortText = ""
    seniority: ShortText = ""
    totalYears: ShortText = ""
    occupationYears: ShortText = ""
    qualification: ShortText = ""
    study: ShortText = ""
    certifications: LongText = ""
    languages: Annotated[List[Language], Field(max_length=50)] = []
    department: ShortText = ""
    skills: Annotated[List[Skill], Field(max_length=200)] = []
    skillsChecked: bool = False
    targetOccupations: Annotated[List[TargetOccupation], Field(max_length=50)] = []
    ratings: Annotated[Dict[ShortText, Rating], Field(max_length=500)] = {}
    topSkills: Annotated[List[ShortText], Field(max_length=50)] = []
    aiFamiliarity: ShortText = ""
    aiInterest: ShortText = ""
    aiRoles: Annotated[List[ShortText], Field(max_length=50)] = []
    aiRoleOther: ShortText = ""
    generalInterests: Annotated[List[ShortText], Field(max_length=50)] = []
    generalInterestOther: ShortText = ""
    submittedAt: Optional[ShortText] = Field(default=None, description="Ignored: the server records the time.")

    @field_validator("consent")
    @classmethod
    def consent_given(cls, value: bool) -> bool:
        if not value:
            raise ValueError("consent is required to save a profile")
        return value

    def to_record(self) -> dict:
        """The profile fields in saved-file order, without the server-assigned ones."""
        return self.model_dump(exclude={"profileId", "submittedAt"})


class Submission(BaseModel):
    """The timestamp record of one submitted profile."""

    profileId: str = Field(examples=["CV01"])
    submittedAt: str = Field(description="Exact submission time in UTC (ISO 8601).", examples=["2026-12-17T13:42:09.547Z"])
    submittedDate: str = Field(description="Date in the backend's time zone.", examples=["2026-12-17"])
    submittedTime: str = Field(description="Time in the backend's time zone.", examples=["19:12:09"])
    timeZone: str = Field(examples=["UTC+05:30"])
    file: str = Field(examples=["datasets/profiles/profile_CV01.json"])


class Health(BaseModel):
    status: Literal["ok"] = "ok"
