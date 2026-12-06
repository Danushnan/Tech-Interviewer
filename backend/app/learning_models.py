from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from .bank import SKILLS

Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=220)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]
Identifier = Annotated[str, StringConstraints(pattern=r'^[a-zA-Z0-9_-]{1,80}$')]
SkillId = Annotated[str, StringConstraints(pattern='^(?:' + '|'.join(SKILLS) + ')$')]
Source = Literal['cv', 'job_description', 'cover_letter', 'user']
Kind = Literal[
    'technical_skill',
    'role',
    'education',
    'project',
    'experience',
    'achievement',
    'requirement',
    'responsibility',
    'preparation_topic',
]
TaskKind = Literal[
    'behavioural', 'star', 'project', 'review', 'concept', 'quiz', 'feedback', 'focused', 'full', 'resource'
]
Priority = Literal['high', 'medium', 'low']
Mode = Literal['diagnostic', 'full', 'behavioural', 'cv', 'technical', 'weak', 'custom']


class Schema(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Candidate(Schema):
    name: Short
    role: Short
    company: str = Field(default='', max_length=120)
    interview_date: date | None = None
    horizon_days: int = Field(default=14, ge=1, le=180)
    experience: Short = 'Student / recent graduate'
    interview_type: Short = 'General'
    minutes_per_day: int = Field(default=30, ge=5, le=120)
    focus: list[SkillId] = Field(default_factory=list, max_length=12)
    consent_ai: bool = False


class DocumentText(Schema):
    filename: str = Field(default='', max_length=255)
    text: str = Field(max_length=16000)


class Documents(Schema):
    cv: DocumentText | None = None
    job_description: DocumentText | None = None
    cover_letter: DocumentText | None = None
    manual: str = Field(default='', max_length=8000)


class ExtractionRequest(Schema):
    candidate: Candidate
    documents: Documents


class Claim(Schema):
    kind: Kind
    text: Note
    source: Source
    excerpt: str = Field(default='', max_length=600)


class TargetHint(Schema):
    text: Short
    excerpt: Short


class ProfileExtraction(Schema):
    claims: list[Claim] = Field(max_length=40)
    inferences: list[Note] = Field(max_length=8)
    target_role: TargetHint | None = None
    target_company: TargetHint | None = None


class CompactClaim(Claim):
    text: Short
    excerpt: str = Field(min_length=1, max_length=220)


class ProfileExtractionDraft(ProfileExtraction):
    # Generation stays concise; confirmed profiles retain the original editing limits.
    claims: list[CompactClaim] = Field(max_length=16)
    inferences: list[Note] = Field(max_length=3)


class ConfirmProfile(ExtractionRequest):
    claims: list[Claim] = Field(max_length=40)


class SelfReport(Schema):
    answers: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1800)]] = (
        Field(min_length=5, max_length=5)
    )
    confidence: dict[SkillId, Annotated[int, Field(ge=1, le=5)]] = Field(default_factory=dict, max_length=12)


class SelectionItem(Schema):
    id: Identifier
    wording: Short | None = None


class Selection(Schema):
    questions: list[SelectionItem] = Field(min_length=1, max_length=8)
    rationale: Short


class FollowUp(Schema):
    question: Short | None = None


class StartInterview(Schema):
    mode: Mode
    input_mode: Literal['text', 'voice'] = 'text'
    skill_ids: list[SkillId] = Field(default_factory=list, max_length=4)
    question_id: Identifier | None = None
    task_id: Identifier | None = None


class Pause(Schema):
    start: float = Field(ge=0, le=180)
    end: float = Field(gt=0, le=180)

    @model_validator(mode='after')
    def ordered(self):
        if self.end <= self.start:
            raise ValueError('Pause end must follow its start')
        return self


class Speech(Schema):
    duration_seconds: float = Field(ge=0, le=180)
    word_count: int = Field(ge=0, le=3000)
    words_per_minute: float = Field(ge=0, le=3000)
    filler_count: int = Field(ge=0, le=3000)
    fillers_per_minute: float = Field(ge=0, le=3000)
    pauses: list[Pause] = Field(max_length=90)


class TurnRequest(Schema):
    prompt_id: Identifier
    answer: str | None = Field(default=None, max_length=6000)
    speech: Speech | None = None
    speech_receipt: str | None = Field(default=None, max_length=100)

    @field_validator('answer')
    @classmethod
    def clean(cls, answer):
        if answer is None:
            return None
        if len(answer.strip()) < 3:
            raise ValueError('Enter an answer or skip the question.')
        return answer.strip()


class DimensionScore(Schema):
    dimension: Identifier
    score: Annotated[int, Field(strict=True, ge=1, le=5)]
    evidence: Short
    rationale: Note
    improvement: Note
    skill_ids: list[SkillId] = Field(max_length=3)


class QuestionReview(Schema):
    question_id: Identifier
    dimensions: list[DimensionScore] = Field(max_length=10)
    strength: Note | None = None
    improvement: Note
    next_step: Note
    outline: list[Short] = Field(default_factory=list, max_length=4)


class InterviewReview(Schema):
    summary: Note
    reviews: list[QuestionReview] = Field(max_length=8)


class TaskDraft(Schema):
    title: Short
    description: Note
    skill_ids: list[SkillId] = Field(min_length=1, max_length=4)
    kind: TaskKind
    minutes: Annotated[int, Field(strict=True, ge=5, le=45)]
    priority: Priority
    criteria: Short
    reasons: list[Short] = Field(min_length=1, max_length=3)
    evidence_ids: list[Identifier] = Field(default_factory=list, max_length=3)
    requirement_indices: list[Annotated[int, Field(ge=0, le=39)]] = Field(default_factory=list, max_length=3)
    question_id: Identifier | None = None
    resource_id: Identifier | None = None


class TaskRecommendations(Schema):
    tasks: list[TaskDraft] = Field(min_length=1, max_length=18)


class PlanCommand(Schema):
    message: Note


class Operation(Schema):
    action: Literal['add', 'remove', 'move', 'prioritise', 'add_topic', 'remove_topic', 'budget']
    task_id: Identifier | None = None
    task: TaskDraft | None = None
    day: date | None = None
    priority: Priority | None = None
    skill_id: SkillId | None = None
    minutes_per_day: Annotated[int, Field(strict=True, ge=5, le=120)] | None = None

    @model_validator(mode='after')
    def valid_fields(self):
        required = {
            'add': {'task'},
            'remove': {'task_id'},
            'move': {'task_id', 'day'},
            'prioritise': {'task_id', 'priority'},
            'add_topic': {'skill_id'},
            'remove_topic': {'skill_id'},
            'budget': {'minutes_per_day'},
        }[self.action]
        allowed = required | ({'day'} if self.action == 'add' else set())
        fields = {
            key for key in type(self).model_fields if key != 'action' and getattr(self, key) is not None
        }
        if not required <= fields <= allowed:
            raise ValueError(f'Incorrect fields for {self.action}')
        return self


class PlanResponse(Schema):
    message: Note
    operations: list[Operation] = Field(default_factory=list, max_length=8)


class TaskEdit(Schema):
    completed: bool | None = None
    pinned: bool | None = None
    priority: Priority | None = None
    day: date | None = None
    irrelevant: bool = False


class TopicChange(Schema):
    skill_id: SkillId
    enabled: bool


class ProposalEdit(Schema):
    day: date | None = None
    priority: Priority | None = None


class Correction(Schema):
    observation_id: Identifier
    note: Note


class ActivityDraft(Schema):
    fields: dict[Identifier, Annotated[str, StringConstraints(max_length=2400)]] = Field(max_length=5)
    review: bool = False
    complete: bool = False


class ActivityFeedback(Schema):
    suggestions: list[Short] = Field(min_length=1, max_length=3)
