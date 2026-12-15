# Prepwise implementation report

## Repository baseline

The work is on `codex/base-app`, based on `app` commit `af4513da3be42dc1cca644e49abf36009b1a0e5f`.

The MVP supplied the Prepwise name, React/Vite and FastAPI stack, an SQLite/MySQL workspace repository, cookie isolation, document extraction, basic local speech processing and a one-question coach. It also included a 12-question bank, a starter scheduler, a browser-only demo and tests for those original API paths.

The implementation keeps the stack and workspace transaction model. The new browser interface uses the server-backed workflow in every mode. The original API routes still serve legacy callers, while their responses omit the new interview's internal state. Legacy profile inputs can prefill the new review. Legacy single-question interview journals remain on the legacy API.

## What shipped

- The candidate wizard records the role, company, date or editable preparation period, experience, interview type and available time. PDF, DOCX, TXT and manual text feed an editable profile with source references and job-description target suggestions.
- Five reflections come before a four-question, behavioural-led diagnostic with CV and technical questions. Its summary supports evidence challenges and shows skills with no observations.
- The SQL seed catalogues supply 37 stable skills and 70 original questions. Full mocks contain eight primary questions, with dedicated behavioural, CV, technical, priority and custom modes.
- The scheduler selects days from the available preparation window. Activities include guided STAR drafting, concept and retrieval practice, focused and full mock interviews, feedback reviews and curated resources. Completed STAR stories are available before future interviews.
- The preparation plan exposes case-specific rationales, task priority and date edits, pins, removal as irrelevant, topic editing and daily time previews. The assistant, regeneration and post-interview adaptation all present approval previews. Revisions record the applied changes.
- The interview room shows the current question, optional read-aloud, earlier turns, remaining progress and a timer. Submitting, skipping, leaving and returning use persisted turn IDs. Voice mode records locally in the browser, sends the recording to the local FastAPI process for Whisper and returns editable text.
- Reports use evidence-bearing per-question rubrics, a qualified practice benchmark and suggested next steps. Report finalisation writes the report and observations in a transaction. Feedback updates aggregated skills and proposes an upcoming activity when the evidence and schedule support one.
- Dashboard, progress and history use persisted results. Interview deletion removes evidence and invalidates dependent comparisons. Personal and synthetic workspaces can be cleared independently.

## Architecture decisions

The workspace remains one transactionally mutated JSON row on SQLite or MySQL. Two seeded SQL tables provide stable bank definitions. Server-side model calls use the selected OpenAI or OpenRouter provider with Pydantic validation, bounded retries, transport timeouts and workflow-specific evidence and ID checks. The model recommends actions. The scheduler, rubric aggregation, benchmark and dashboard calculations run locally. Adaptation uses the updated skill estimate and current plan capacity.

The two coursework references informed the annotated end-to-end workflow in the [architecture document](SYSTEM_ARCHITECTURE.md). The later four-to-five reflection direction and the eight-question full mock shaped the implementation. The video-transcript quiz idea remains a future extension. Concept practice currently uses original prompts and curated references.

User agency comes from explicit text-sharing consent, directly editable candidate information, separate self-reported confidence, the ability to dispute a score's evidence and approval of material changes. Optional speech metrics are descriptive and excluded from scores. The benchmark threshold measures practice rubric performance and does not predict hiring outcomes.

## Verification

| Check | Result |
| --- | --- |
| Python unit and integration suite | 27 passed, 1 optional MySQL test skipped. Includes synthetic and private flows, document extraction, mocked provider output and errors, scheduling, evidence, duplicate submissions, approvals, deletions and speech fixtures. |
| Playwright in installed Chrome | 3 tests passed. Covers the coursework journey, editable voice transcript with a simulated microphone and retry after a workspace request fails. |
| Local Whisper smoke test | The transcription endpoint returned HTTP 200 using `tiny.en` on CPU with a generated WAV. It recognised the 16-word sample and returned 7.66 seconds of audio metrics. Bounded PyAV decoding works with the installed runtime. |
| Browser layouts | Inspected screenshots for profile review, diagnostic, plan, dashboard, practice, interview, feedback, progress and history. Responsive checks covered widths from 320 px through 1440 px, including mobile plan navigation and keyboard skip-link focus. |
| Static checks | Ruff, Python compilation, TypeScript, ESLint and Vite production build passed. The frontend dependency audit reported no advisories after updating Playwright. |

The live OpenAI/OpenRouter path requires compatible credentials. Provider requests and responses were exercised with mocks. MySQL needs a local server and the `TEST_MYSQL_URL` environment variable. Physical microphone recording was not exercised.

## Remaining scope

The local browser cookie is the workspace identity. Account sign-in, synchronisation across devices, document OCR, video-transcript quizzes and automatic retention are possible extensions. Current data deletion acts on the active workspace. Document and answer text is stored unencrypted in the local database. No usability-study results or participant data are included.
