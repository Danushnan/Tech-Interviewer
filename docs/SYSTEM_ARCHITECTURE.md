# Prepwise system architecture

Prepwise implements the coursework’s six-stage learning loop. The system design reference specifies document onboarding, a behavioural diagnostic, a plan with explainable reasoning, a task dashboard, eight selected practice questions and a rubric feedback loop. The brainstorming reference adds technical concepts, a default two-week window, local transcription, student agency and a think-aloud study. The implementation combines these into a behavioural-led diagnostic with CV and technical coverage. An unknown date starts an editable 14-day period.

## 1. End-to-end architecture

The left side follows the student's experience. The right side describes the code that handles each stage. The arrows across the columns show where the student submits information or reviews the result.

```mermaid
flowchart LR
  subgraph Visible["Human-visible flow · React and TypeScript"]
    direction TB
    U1["1. Enter target and documents"]
    U2["2. Review profile and answer diagnostic"]
    U3["3. Review plan and request changes"]
    U4["4. Track activities on dashboard"]
    U5["5. Answer one question at a time"]
    U6["6. Review feedback and adaptation"]
    U1 --> U2 --> U3 --> U4 --> U5 --> U6 --> U4
  end
  subgraph Implemented["Implementation flow · FastAPI"]
    direction TB
    V1["Validate files and extract text"]
    M1["LLM · Extract structured profile"]
    M2["LLM · Select diagnostic IDs and evaluate"]
    M3["LLM · Recommend tasks and interpret requests"]
    V2["Validate references and schedule activities"]
    V3["Read state and calculate dashboard progress"]
    M4["LLM · Select practice IDs and follow up"]
    M5["LLM · Review answers against question rubric"]
    V4["Aggregate evidence and compute adaptation"]
    DB[("SQLite or MySQL")]
    V1 --> M1
    M3 --> V2
    M5 --> V4
    M2 --> DB
    V2 --> DB
    DB --> V3
    V4 --> DB
    DB --> M4
  end
  U1 --> V1
  M1 --> U2
  U2 <--> M2
  U3 <--> M3
  V2 --> U3
  V3 --> U4
  U5 <--> M4
  U5 --> M5
  V4 --> U6
  U6 -->|"approve changes"| V2
```

The browser uses same-origin JSON and multipart requests. Vite and Nginx proxy `/api` to FastAPI. Personal and synthetic workspaces use separate opaque cookies and rows. The chosen provider runs server-side. A coloured mode label distinguishes synthetic example scoring and private practice.

| Visible feature | Input and deterministic processing | Model output | Persistence and student control |
| --- | --- | --- | --- |
| Interview details and profile | Role, dates, budget, source text, selected sharing mode. Extract, normalise and verify source excerpts. | Claims with type, source and verbatim excerpt. Suggestions appear as unconfirmed inferences. | Only confirmation saves the details. The student can edit claims, supply their own and remove documents. |
| Initial assessment | Five reflections and optional confidence by skill. Filter and balance bank questions. | Four bank IDs and optional wording, then evidence-bearing rubric review. | Store reflections, turns, rubric and estimates. The student can skip, resume and challenge observations. |
| Plan and assistant | Profile, constraints, evidence, existing tasks and the explicit request. Validate IDs, date and capacity. | Task drafts or bounded operations with brief rationale. | Schedule first plan locally. Preview substantive edits and approve or dismiss. Completed and pinned work survives regeneration. |
| Dashboard | Tasks, upcoming dates, active interview target, latest sessions and skill evidence. | Ordinary queries and calculations. | Completion updates the workspace immediately. Progress tracks task completion independently of skill estimates. |
| Practice and transcription | Filter by mode, topics, difficulty and previous questions. Local audio service produces editable text. | Bank selections and bounded contextual follow-ups. | Each accepted turn is saved. Students decide which transcript to submit and can leave, switch input, skip or end. |
| Feedback, history and progress | Review transcript against permitted rubric and validate evidence. Compute score, estimates and plan adaptation. | Per-question dimensions, evidence, concise feedback and next steps. | Finalise report and observations atomically. Students can challenge evidence, change adaptation proposals and delete interview records. |

## 2. Onboarding and candidate profile

```mermaid
flowchart LR
  U["Student enters target and chooses text sharing"] --> D["Attach documents, paste text or type experience"]
  D --> V["Validate size, format and extractable text"]
  V --> N["PDF, DOCX or TXT extraction and whitespace normalisation"]
  N --> C{"External AI enabled?"}
  C -->|Yes| M["LLM · typed claims and inferences"]
  C -->|Private or synthetic| L["Local extraction of labelled lines"]
  M --> E["Validate schema and verify source excerpts"]
  L --> E
  E --> R["Student reviews, edits and confirms"]
  R --> P[("Workspace candidate, documents and confirmed claims")]
  R --> X["Remove a source or add manual detail"]
```

PDF and DOCX originals are opened transiently for extraction. Source text and original file names are retained only with the saved profile. Claims carry source labels and excerpts where available. Edits made by the student become user-input claims. Extracted but unconfirmed suggestions are separate and do not become candidate qualifications. Missing CV details are treated as unknown.

## 3. Initial assessment and skill estimation

```mermaid
flowchart LR
  A["Student completes five reflections"] --> P[("Reflections and optional confidence")]
  P --> S["Rank skills and build filtered bank shortlist"]
  S --> M["LLM · select four different IDs"]
  M --> T["Validate opener and balanced coverage"]
  T --> Q["Ask intro, behavioural, CV and technical questions one at a time"]
  Q --> E["LLM · evidence-bearing rubric review"]
  E --> V["Validate question, dimension, skill and excerpt"]
  V --> U["Aggregate observations by skill and session"]
  U --> DB[("Evidence history and report")]
  DB --> R["Student reviews summary and challenges an observation"]
  R -->|"if challenged"| U
```

The diagnostic allows up to 10 minutes and two total follow-ups. Up to one follow-up is asked per primary question. Self-reported confidence remains separate from observed proficiency and affects preparation ranking.

## 4. Plan generation and collaborative editing

```mermaid
flowchart LR
  S[("Confirmed profile, evidence and current tasks")] --> L["LLM · task drafts or bounded change operations"]
  U["Student requests a change or explanation"] --> L
  L --> V["Validate skill, question, evidence, resource and task IDs"]
  V --> C["Deterministic day and capacity checks"]
  C -->|"First plan"| P[("Scheduled tasks and revision")]
  C -->|"Material changes"| X["Student reviews preview"]
  X -->|"Approve"| R["Revalidate against current revision"]
  R --> P
  X -->|"Dismiss or edit"| A["Close proposal or update preview"]
  P --> D["Dashboard and plan render saved schedule"]
```

The scheduler considers dates from today up to the day before the target date. An unknown date uses the saved start day plus the chosen period. Drafts are ordered by priority. The scheduler distributes them across dates by index, then searches the closest dates with enough capacity. It removes duplicates by activity type, question and skill combination. Completed and pinned tasks take precedence during generation. An activity that does not fit is not booked. A missed activity remains visible for manual rescheduling. Day, budget, role requirement and evidence references are validated on the server.

## 5. Practice interview conversation

```mermaid
flowchart LR
  U["Student chooses mode and input"] --> F["Filter by topics, level, recent questions and role"]
  F --> L["LLM · ordered bank IDs and optional tailored wording"]
  L --> V["Validate allowed IDs, count and category mix"]
  V --> P[("Session, question snapshots and prompt ID")]
  P --> Q["Show current question only"]
  Q --> A["Submit answer, skip or end"]
  A --> M["LLM · bounded follow-up decision"]
  M --> T["Save turn under the active prompt ID"]
  T --> P
  T -->|"All questions, timer or end"| R["Feedback can be generated"]
```

The full mock has eight primary questions and a 30-minute window. Focused interviews contain fewer questions. Primary question progress stays fixed during a follow-up. A repeated turn request with the same prompt ID returns the latest saved session. Refresh reads stored state and does not initiate another model call.

## 6. Voice transcription

```mermaid
flowchart LR
  R["Student selects Record and grants microphone permission"] --> W["Browser MediaRecorder with bounded recording time"]
  W --> A["Validate media type, payload and decoded duration"]
  A --> L["Local faster-whisper CPU inference"]
  L --> S["Compute approximate word pace, fillers and segment pauses"]
  L --> E["Delete temporary audio"]
  S --> U["Student edits the transcript or switches to text"]
  U --> P[("Confirmed answer and optional speech observations")]
  P --> M["Submitted text enters the same rubric workflow as typed answers"]
```

Speech estimates use a detected word count and recording duration. Pauses need actual segment timestamps. The audio and delivery metrics are excluded from the grading prompt. Voice and text share the same substantive rubric.

## 7. Feedback, skill updates and adaptation

```mermaid
flowchart LR
  T[("Submitted interview turns")] --> L["LLM · evaluate against question-specific rubric"]
  L --> V["Validate dimension IDs, score bounds, excerpt and relevant skill IDs"]
  V --> C["Calculate benchmark and update skill estimates"]
  C --> P[("Save report and append observations in one transaction")]
  P --> A["Choose a weak assessed skill with relevant upcoming activity"]
  A --> D["Preview added or reprioritised activity"]
  D --> U{"Student decision"}
  U -->|"Edit"| D
  U -->|"Approve"| S[("Update future schedule")]
  U -->|"Dismiss"| G["Current plan remains available"]
  S --> G["Dashboard loads saved progress"]
```

Skill definitions live in `backend/app/bank.py` and seed into SQL. The categories are behavioural, CV and experience, technical concepts and interview communication. Each entry has an immutable ID, description and scoring dimension. Questions bind relevant skills to dimensions. Behavioural rubrics use relevance, structure, evidence, contribution, outcomes and clarity as applicable. Introductory questions have a narrower rubric. CV rubrics include reasoning, personal contribution and confirmed context, while technical rubrics emphasise correctness, reasoning, trade-offs and clarity.

Rubric anchors are 1 limited evidence, 2 partial demonstration with substantial gaps, 3 adequate, 4 strong with minor gaps and 5 clear and well-supported. A score needs a verbatim answer excerpt. A dimension without sufficient evidence is omitted. To calculate the 0–100 practice score, average the rated dimensions for each question, average the scored questions equally, then multiply by 20 and round. The default **70/100** pass threshold is configurable. The pass or fail label applies to a full mock with at least six scored primary answers. Otherwise the label is **Insufficient evidence**.

Per-skill observations scale rubric points by 20. Multiple observations from the same session are averaged into one session value. The initial estimate is the first session value. Each subsequent session moves the estimate 30% toward its new value, capped at 12 points per session in either direction. Three supporting sessions mark an estimate as established. Challenges exclude the disputed observation from aggregation. Comparisons require at least two sessions. Report summaries remain snapshots of their original evaluation. Deleting an interview removes its transcript and observations and invalidates dependent comparison snapshots.

## 8. Persistence and relationships

```mermaid
erDiagram
  WORKSPACES ||--|| CANDIDATE : contains
  WORKSPACES ||--o{ INTERVIEWS : contains
  WORKSPACES ||--o{ TASKS : contains
  WORKSPACES ||--o{ PLAN_REVISIONS : contains
  WORKSPACES ||--o{ PROPOSALS : contains
  CANDIDATE ||--o{ DOCUMENTS : cites
  CANDIDATE ||--o| SELF_REPORT : completes
  INTERVIEWS ||--o{ TURNS : records
  INTERVIEWS ||--o| REPORTS : produces
  INTERVIEWS ||--o{ OBSERVATIONS : yields
  OBSERVATIONS }o--|| SKILLS_BANK : assesses
  TURNS }o--|| QUESTIONS_BANK : references
  TASKS }o--o{ SKILLS_BANK : practises
  TASKS }o--o| QUESTIONS_BANK : may_use
  TASKS ||--o| ACTIVITY_DRAFTS : contains
  PROPOSALS }o--o| INTERVIEWS : may_follow
```

The diagram shows logical relationships. The physical schema has three tables. `workspaces` stores a JSON payload in one transactionally updated row per cookie. `skills_bank` and `questions_bank` have individually keyed SQL rows with JSON definitions. IDs inside the workspace payload are checked by application logic. SQLite uses `BEGIN IMMEDIATE`, and MySQL takes a row lock with `SELECT … FOR UPDATE`. Plan proposal versions prevent applying previews against different input state. Completed interviews are checked under the lock before observations are appended.

## Model boundary and recovery

The server assembles small purpose-specific JSON contexts. Dedicated prompts mark documents and answers as untrusted. The model returns a JSON object, which must pass Pydantic and workflow-specific checks before state changes. Important prompt and rubric versions are recorded in code. Provider failures are surfaced with retry or private-checklist options. Submitted turns and prior plans remain available.

In the synthetic workspace, a bounded local rubric uses writing cues to illustrate the UI and adaptation. Private practice provides question guides and constructive checklists. Synthetic example estimates belong to their own workspace. Together these modes allow local demonstrations and opt-in AI usage without sending audio to the external provider.
