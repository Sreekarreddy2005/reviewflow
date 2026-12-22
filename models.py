"""Shared submission and assessment contracts."""
import re
import io
import base64
from typing import Annotated, Literal
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Email = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=200,
                                         pattern=r'^[a-zA-Z0-9._+%-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Login(BaseModel):
    email: Email
    password: str = Field(min_length=1, max_length=200)


class PasswordChange(BaseModel):
    current: str = Field(min_length=1, max_length=200)
    new: str = Field(min_length=12, max_length=200)


class Account(Login):
    name: Short
    password: str = Field(min_length=12, max_length=200)
    role: Literal["submitter", "reviewer"] = "submitter"


class Check(Record):
    requirement: Text
    stdin: str = Field(max_length=3000)
    expected: Text


class Project(Record):
    name: Short
    owner: Email | Literal[''] = ''
    repo: str = Field(pattern=r'^https://github\.com/[A-Za-z0-9_-][A-Za-z0-9._-]{0,99}/[A-Za-z0-9_-][A-Za-z0-9._-]{0,99}$')
    runtime: Literal["python", "node", "static"]
    entry: str = Field(default="main.py", pattern=r'^[a-zA-Z0-9_][a-zA-Z0-9_./-]{0,127}$')
    checks: list[Check] = Field(min_length=1, max_length=15)
    ai: bool = False
    auto: bool = False
    threshold: int = Field(default=90, ge=90, le=100)

    @model_validator(mode="after")
    def validate_policy(self):
        if '..' in self.entry or '//' in self.entry:
            raise ValueError("Invalid entry point")
        if self.auto and (not self.ai or self.runtime == 'static'):
            raise ValueError("Automatic approval requires AI and an executable project profile")
        return self


class TestCase(Record):
    title: Short
    want: Text
    got: Text
    result: Literal["Pass", "Fail", "Blocked"]


def normalize_image(data):
    try:
        prefix, encoded = data.split(',', 1)
        if prefix not in {'data:image/png;base64', 'data:image/jpeg;base64', 'data:image/webp;base64'}:
            raise ValueError()
        raw = base64.b64decode(encoded, validate=True)
        if len(raw) > 2_000_000:
            raise ValueError()
        with Image.open(io.BytesIO(raw), formats=['PNG','JPEG','WEBP']) as im:
            if im.width*im.height > 10_000_000:
                raise ValueError()
            im.thumbnail((1700, 1700))
            out = io.BytesIO()
            im.convert('RGB').save(out,'JPEG',quality=88)
            return 'data:image/jpeg;base64,'+base64.b64encode(out.getvalue()).decode()
    except Exception as exc:
        raise ValueError("Invalid image or image too large") from exc


def normalize_pdf(data):
    if not data:
        return ''
    try:
        encoded = data.split(',', 1)[1] if data.startswith('data:application/pdf;base64,') else data
        raw = base64.b64decode(encoded, validate=True)
        if not raw or len(raw) > 8_000_000 or not raw.startswith(b'%PDF-'):
            raise ValueError()
        return base64.b64encode(raw).decode()
    except Exception as exc:
        raise ValueError("Invalid PDF or PDF exceeds 8 MB") from exc


TRACKS = (
    '',
    'L1 · GenAI & LLM Application Engineering',
    'L2 · MLOps & AI Infrastructure Engineering',
    'L3 · Data Engineering for AI Systems',
    'L4 · AI/ML Research & Data Science',
    'L5 · AI Security & Red Teaming',
    'L6 · Computer Vision Engineering',
)


class Submission(Record):
    track: Literal[
        '',
        'L1 · GenAI & LLM Application Engineering',
        'L2 · MLOps & AI Infrastructure Engineering',
        'L3 · Data Engineering for AI Systems',
        'L4 · AI/ML Research & Data Science',
        'L5 · AI Security & Red Teaming',
        'L6 · Computer Vision Engineering',
    ] = ''
    overview: Text
    problem: Text
    problem_pdf: str = Field(default='', max_length=11200000)
    problem_pdf_name: str = Field(default='', max_length=160)
    expected: Text
    current: Text
    tests: list[TestCase] = Field(min_length=1, max_length=50)
    block: str = Field(default='', max_length=3000)
    evidence: str = Field(default='', max_length=5000)
    link: str = Field(default='', max_length=800, pattern=r'^(https://[^\s]+)?$')
    shots: list[str] = Field(default_factory=list, max_length=4)
    ref: str = Field(default='HEAD', pattern=r'^[a-zA-Z0-9_][a-zA-Z0-9_./-]{0,125}$')
    archive: str = Field(default='', max_length=11200000)
    previous: int = Field(ge=0)

    @field_validator('shots')
    @classmethod
    def clean(cls, value):
        return [normalize_image(x) for x in value]

    @field_validator('problem_pdf')
    @classmethod
    def clean_pdf(cls, value):
        return normalize_pdf(value)


class Decision(Record):
    status: Literal["Approved", "Revision required", "Discussion requested", "Rejected"]
    note: Text
    acknowledged: bool = False


class Observation(Record):
    area: Literal["architecture", "reliability", "performance", "evidence", "functionality"]
    severity: Literal["critical", "major", "minor"]
    source: str
    gap: str
    correction: str


class Assessment(Record):
    criterion: int
    verdict: Literal["supported","contradicted","unclear"]
    source: str
    reason: str


class AIReport(Record):
    summary: str
    criteria: list[Assessment]
    evidence: Literal["supports","contradicts","unclear"]
    visual_notes: str
    findings: list[Observation]
