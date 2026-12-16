export type Source = "demo" | "private" | "ai";
export type Page = "dashboard" | "plan" | "practice" | "progress" | "history" | "profile" | "bank" | "assessment";
export type DocumentKey = "cv" | "job_description" | "cover_letter";
export type Mode = "diagnostic" | "full" | "behavioural" | "cv" | "technical" | "weak" | "custom";
export type InputMode = "text" | "voice";
export type Priority = "high" | "medium" | "low";
export type PersonalProvider = "openai" | "anthropic";

export type Candidate = {
  name: string; role: string; company: string; interview_date: string | null; horizon_days: number;
  experience: string; interview_type: string; minutes_per_day: number; focus: string[]; consent_ai: boolean;
};
export type DocumentText = { filename: string; text: string };
export type Documents = Record<DocumentKey, DocumentText | null> & { manual: string };
export type Claim = {
  kind: string; text: string; source: DocumentKey | "user"; excerpt: string;
};
export type SelfReport = { answers: string[]; confidence: Record<string, number> };
export type Evidence = {
  id: string; session_id: string; question_id: string; skill_id: string; dimension: string; score: number;
  excerpt: string; rationale: string; improvement: string; created_at: string;
};
export type Skill = {
  id: string; name: string; category: string; description: string; rubric: string;
  score: number | null; previous: number | null; samples: number; sessions: number;
  status: string; confidence: number | null; last_assessed: string | null; evidence: Evidence[];
};
export type Task = {
  id: string; title: string; description: string; skill_ids: string[]; kind: string; minutes: number;
  priority: Priority; criteria: string; reasons: string[]; evidence_ids: string[]; requirement_indices: number[];
  question_id: string | null; date: string; completed: boolean; pinned: boolean; resource: Resource | null;
  evidence: Evidence[];
};
export type Resource = { title: string; url: string };
export type Question = {
  id: string; title: string; category: string; skill_ids: string[]; difficulty: string; expected: string;
  source: string;
};
export type Speech = {
  duration_seconds: number; word_count: number; words_per_minute: number; filler_count: number;
  fillers_per_minute: number; pauses: { start: number; end: number }[];
};
export type Turn = {
  id: string; question_id: string; question: string; followup: boolean; answer: string | null; speech: Speech | null;
};
export type Prompt = { id: string; question: string; followup: boolean };
export type Dimension = {
  dimension: string; score: number; evidence: string; rationale: string; improvement: string; skill_ids: string[];
};
export type Review = {
  question_id: string; dimensions: Dimension[]; strength: string | null; improvement: string;
  next_step: string; outline: string[];
};
export type Report = {
  summary: string; reviews: Review[]; score: number | null; benchmark: string; threshold: number;
  skill_ids: string[]; evidence_level: string;
  skills: { id: string; score: number; previous: number | null; samples: number }[];
};
export type Interview = {
  id: string; title: string; mode: Mode; input_mode: InputMode; source: Source; task_id: string | null;
  started_at: string; expires_at: string; finished_at: string | null; duration_seconds: number | null;
  status: "active" | "ready" | "completed"; position: number; total_questions: number;
  questions_answered: number; rationale: string; prompt: Prompt | null; turns: Turn[]; report: Report | null;
};
export type Proposal = {
  id: string; origin: string; session_id: string | null; message: string; preview: string[];
  editable: boolean;
};
export type Activity = { fields: Record<string, string>; suggestions: string[]; updated_at: string };
export type Workspace = {
  version: number;
  synthetic: boolean; candidate: Candidate; documents: Documents; claims: Claim[]; confirmed: boolean;
  self_report: SelfReport | null; tasks: Task[]; interviews: Interview[]; skills: Skill[]; self_questions: string[];
  generated: boolean; voice_enabled: boolean; provider: PersonalProvider | "openrouter" | "demo";
  ai_configured: boolean; personal_provider: PersonalProvider | null; personal_key_available: boolean;
  openrouter_available: boolean; key_storage_enabled: boolean; deadline: string; today: string;
  days_left: number; proposals: Proposal[]; revisions: { id: string; date: string; label: string; changes: string[] }[];
  progress: { today_total: number; today_completed: number; overall_total: number; overall_completed: number;
    minutes_remaining: number; missed: number };
  corrections: { observation_id: string; note: string; date: string }[];
  activities: Record<string, Activity>;
};
export type Start = {
  mode: Mode; input_mode?: InputMode; skill_ids?: string[]; question_id?: string; task_id?: string;
};
export type Bank = { questions: Question[]; resources: Record<string, Resource> };
export type Save = (data: Workspace) => void;
