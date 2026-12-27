"""API request/response models. JSON uses camelCase to match the TypeScript types in web/lib/types.ts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

RoundKind = Literal["coding", "fundamentals", "resume"]
Difficulty = Literal["standard", "top"]
Mode = Literal["voice", "text"]
Language = Literal["cpp", "java", "python", "javascript"]
CodingStage = Literal["solve", "review", "result"]


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


# ---------------------------------------------------------------- problems and the judge


class Example(ApiModel):
    input: str
    output: str
    explanation: str | None = None


class ProblemView(ApiModel):
    """What the browser may see of a variant. Never includes reference solution, tricky inputs,
    follow-up key points or unrevealed hints."""

    id: UUID
    title: str
    difficulty: Literal["easy", "medium", "hard"]
    pattern: str
    statement: list[str]
    examples: list[Example]
    constraints: list[str]
    starter_code: dict[str, str]


class RubricPart(ApiModel):
    score: float
    max: float
    reason: str


class EfficiencyPart(RubricPart):
    time: str
    space: str


class Trace(ApiModel):
    input: str
    expected: str
    predicted: str
    match: bool
    note: str = ""


class Bug(ApiModel):
    line: int
    description: str


class JudgeReview(ApiModel):
    """Judge output (CLAUDE.md 8.3). ``followups`` holds the questions the interviewer will ask."""

    traces: list[Trace]
    correctness: RubricPart
    efficiency: EfficiencyPart
    edge_cases: RubricPart
    code_quality: RubricPart
    bugs: list[Bug]
    weak_spots_for_followups: list[str] = []
    followups: list[str]
    fully_correct: bool
    confidence: Literal["high", "medium", "low"]
    approach_summary: str = ""
    approach_score: float | None = None  # 0-7, the judge's grade of the approach explanation
    approach_reason: str = ""
    placeholder: bool = False
    executed: bool = False  # the traces are real test runs, not the AI's reading


class CodingProblemView(ApiModel):
    index: int
    problem: ProblemView
    hints_used: int
    hints: list[str]
    submitted: bool
    code: str | None = None
    review: JudgeReview | None = None
    explanation: float | None = None
    score: float | None = None
    fully_correct: bool | None = None
    assessments: list[Assessment] = []
    preparing: bool = False  # the live twist is still being written and checked


class RoundOneResult(ApiModel):
    scores: list[float]
    average: float
    cutoff: int
    any_fully_correct: bool
    fully_correct_index: int | None
    cleared: bool
    reasons: list[str]


class CodingView(ApiModel):
    current: int
    stage: CodingStage
    started_at: datetime | None
    problems: list[CodingProblemView]
    result: RoundOneResult | None


# ---------------------------------------------------------------- round 2 and 3


class ChatLine(ApiModel):
    id: str
    speaker: Literal["ai", "user"]
    text: str


class FundamentalsTopicView(ApiModel):
    subject: str
    topic: str
    status: Literal["done", "current", "pending"]
    depth_reached: int | None = None
    skipped: bool = False


class FundamentalsView(ApiModel):
    started_at: datetime | None
    topics: list[FundamentalsTopicView]
    current: int
    level: int  # 1-4, the depth being asked now
    finished: bool
    chat: list[ChatLine]
    score: float | None
    ai_judged: bool = True


class ResumeProject(ApiModel):
    id: str
    name: str
    summary: str
    stack: list[str]
    type: str = ""
    ownership: str = ""


class ResumeExperience(ApiModel):
    org: str
    title: str
    period: str


class ParsedResume(ApiModel):
    file_name: str
    uploaded_days_ago: int
    projects: list[ResumeProject]
    skills: list[str]
    experience: list[ResumeExperience]


class ResumeClaimView(ApiModel):
    id: str  # project id
    name: str


class ResumeRoundView(ApiModel):
    started_at: datetime | None
    resume: ParsedResume
    is_sample: bool
    claims: list[ResumeClaimView]
    current: int
    step: int  # 0-6 on the ladder
    finished: bool
    chat: list[ChatLine]
    score: float | None


class TalkRequest(ApiModel):
    """One move in Round 2 or 3: open the round, answer, skip the topic (Round 2) or end on time-up."""

    action: Literal["start", "answer", "skip", "end"]
    text: str = Field(default="", max_length=5000)


# ---------------------------------------------------------------- sessions


class CreateSessionRequest(ApiModel):
    role: str
    difficulty: Difficulty = "standard"
    rounds: list[RoundKind] = Field(min_length=1)
    mode: Mode = "text"
    language: Language = "cpp"


class SessionView(ApiModel):
    id: UUID
    role: str
    role_label: str
    difficulty: Difficulty
    mode: Mode
    language: Language
    rounds: list[RoundKind]
    status: Literal["active", "completed", "abandoned"]
    practice_mode: bool
    started_at: datetime
    cutoff: int
    current_round: RoundKind | None
    coding: CodingView | None = None
    fundamentals: FundamentalsView | None = None
    resume: ResumeRoundView | None = None


class HintRequest(ApiModel):
    problem_index: int = Field(ge=0, le=1)


class HintResponse(ApiModel):
    hint: str
    hints_used: int


class SubmitRequest(ApiModel):
    problem_index: int = Field(ge=0, le=1)
    language: Language
    code: str = Field(max_length=50_000)
    approach_given: bool = False


class ChatRequest(ApiModel):
    problem_index: int = Field(ge=0, le=1)
    text: str = Field(min_length=1, max_length=4000)
    code: str = Field(default="", max_length=50_000)
    language: Language = "cpp"


class VoiceTiming(ApiModel):
    """One spoken turn, in milliseconds: from the student's last word to the interviewer's first."""

    pause_ms: int = Field(ge=0, le=600_000)  # silence we waited to be sure they had finished
    reply_ms: int = Field(ge=0, le=600_000)  # server and AI
    voice_ms: int = Field(ge=0, le=600_000)  # until the browser started speaking
    total_ms: int = Field(ge=0, le=600_000)


class Assessment(ApiModel):
    question: str
    score: float  # 0-10
    verdict: Literal["correct", "partial", "wrong", "no_answer"]
    note: str = ""


class ChatResponse(ApiModel):
    reply: str
    followup_index: int = 0
    followups_done: bool = False
    assessment: Assessment | None = None  # the judged answer, in the follow-up stage
    explanation: float | None = None  # current explanation points (0-25), recomputed after each judged answer
    score: float | None = None  # current problem score


class FundamentalsTopicResult(ApiModel):
    subject: str
    topic: str
    depth_reached: int = Field(ge=0, le=4)
    skipped: bool = False
    score: float | None = None  # Phase 5: judged topic score 0-100 (None = old depth-only rule)
    level_scores: list[float | None] = []


class NextRequest(ApiModel):
    """Moves the interview forward.

    Phase 2 stand-ins until the live interviewer arrives (Phase 4/5): the browser reports how many
    follow-ups were answered, which depth each fundamentals topic reached and how many resume ladder
    steps were answered. The server does all the scoring arithmetic.
    """

    followups_answered: int | None = Field(default=None, ge=0, le=4)
    fundamentals: list[FundamentalsTopicResult] | None = None
    resume_answered: int | None = Field(default=None, ge=0, le=50)
    finish_round: bool = False
    end_interview: bool = False


# ---------------------------------------------------------------- scorecard, home, progress, practice


class LinkItem(ApiModel):
    text: str
    href: str


class Moment(ApiModel):
    time: str
    text: str


class CompareGroup(ApiModel):
    label: str
    percentile: float
    peers: int


class RoundScore(ApiModel):
    score: float
    passed: bool | None = None
    # Round 3 only (Phase 5): the two halves of the score and the comparison, when shown.
    absolute: float | None = None
    relative: float | None = None  # percentile among similar past projects for this role
    college_relative: float | None = None
    peers: int | None = None
    compare_note: str | None = None
    groups: list[CompareGroup] = []
    college: str | None = None
    college_points: float | None = None  # e.g. 12.3 of college_max
    college_max: float | None = None


class ScorecardView(ApiModel):
    session_id: UUID
    status: Literal["ready", "pending"]
    date: datetime
    role_label: str
    difficulty: Difficulty
    overall: float | None = None
    verdict: str | None = None
    per_round: dict[str, RoundScore] = {}
    strengths: list[str] = []
    fixes: list[LinkItem] = []
    moments: list[Moment] = []
    practice_mode: bool = False


class Readiness(ApiModel):
    overall: int
    coding: int | None
    fundamentals: int | None
    resume: int | None
    trend: str | None


class WeakSpot(ApiModel):
    label: str
    percent: int
    href: str


class InterviewSummary(ApiModel):
    id: UUID
    date: str
    role: str
    score: int
    passed: bool


class BatchInsight(ApiModel):
    most_missed: str | None
    interviews_this_week: int


class HomeUser(ApiModel):
    name: str
    initial: str


class HomeView(ApiModel):
    user: HomeUser
    placement_season_in_days: int | None
    readiness: Readiness | None
    weak_spots: list[WeakSpot]
    recent: list[InterviewSummary]
    batch: BatchInsight
    default_role: str
    default_role_label: str


class FromTo(ApiModel):
    label: str
    from_: float = Field(alias="from")
    to: float


class ProgressView(ApiModel):
    overall_by_interview: list[float]
    by_area: list[FromTo]
    habits: list[FromTo]
    batch_rank: str | None


class PatternProgress(ApiModel):
    label: str
    done: int
    total: int


class SubjectProgress(ApiModel):
    label: str
    percent: int


class RoleView(ApiModel):
    id: str
    label: str


class ResumeInfo(ApiModel):
    id: UUID
    file_name: str
    uploaded_days_ago: int
    parsed: bool
    parse_status: Literal["none", "pending", "done", "failed"] = "none"
    parse_error: str | None = None
    confirmed: bool = False
    content: ResumeContent | None = None


class ResumeContent(ApiModel):
    """The parsed resume the student can correct before the interview."""

    projects: list[ResumeProject] = Field(default=[], max_length=8)
    skills: list[str] = Field(default=[], max_length=40)
    experience: list[ResumeExperience] = Field(default=[], max_length=8)
    college: str | None = Field(default=None, max_length=200)  # read from the education section


class Profile(ApiModel):
    name: str | None = None
    college: str | None = Field(default=None, max_length=120)
    college_tier: str | None = None
    college_listed: bool = False


class CollegeOption(ApiModel):
    name: str
    tier: str
    nirf_rank: int | None


class ExperienceView(ApiModel):
    id: UUID
    company: str
    role: str
    month: str
    on_campus: bool
    rounds: str
    topics: list[str]
    approved: bool


class CreateExperienceRequest(ApiModel):
    company: str = Field(min_length=1, max_length=80)
    role: str = Field(min_length=1, max_length=80)
    month: str = Field(pattern=r"^\d{4}-\d{2}$", description="YYYY-MM")
    on_campus: bool = True
    rounds: str = Field(default="", max_length=300)
    topics: list[str] = Field(default=[], max_length=15)
    notes: str = Field(default="", max_length=2000)
