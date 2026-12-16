# Prepwise

Prepwise helps students and recent graduates prepare for technology interviews. Confirm your experience and interview target, complete a short diagnostic, review a preparation plan, and practise interviewing. Your answers inform subsequent recommendations, which you can edit, approve or dismiss.

## Start locally

Use Python 3.12 or newer and Node.js 22 or newer. Run these commands from the repository root in PowerShell.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r backend/requirements.txt
Copy-Item .env.example .env
.venv\Scripts\python -m uvicorn backend.app.main:app --reload
```

Start Vite in a second terminal.

```powershell
cd frontend
npm ci
npm run dev
```

Open [Prepwise](http://127.0.0.1:5173). Vite proxies API requests to FastAPI at port 8000. API documentation is available at [the local OpenAPI page](http://127.0.0.1:8000/docs). On macOS or Linux, use `.venv/bin/python` and `cp .env.example .env`.

The server creates its local SQLite file and seeds 37 skills and 70 original questions at startup. To initialise the database before running the server, run `.venv\Scripts\python -c "from backend.app.db import initialise; initialise()"` from the repository root. Existing workspace data is preserved.

## Modes

| Mode | How to use it | What happens |
| --- | --- | --- |
| Synthetic demo | Select **Try synthetic demo** | The fictional candidate and documents are prefilled. Local example scoring demonstrates the complete feedback and adaptation loop. |
| Private practice | Keep external text sharing off | Curated questions, local planning and writing checklists work with your real workspace. Scores appear when you use a scored mode. |
| AI-assisted practice | Add an API key in **Profile & settings → AI provider** or use the server provider, then opt in during the document step | The server uses a structured LLM for profile extraction, selection, follow-ups, task recommendations, requests and rubric feedback. |

To run a coursework session, open the synthetic demo and confirm the prefilled interview details. Review the fictional CV and job description, correct a profile detail and answer the five reflection prompts. After the four-question diagnostic, challenge an interpretation, generate a plan, add or remove a topic and approve the preview. Complete a task on the dashboard, run the eight-question mock, review the feedback and approve or dismiss an adaptation. Use **Profile & settings → Reset demo** to restore the starting scenario. The synthetic CV and job description are also available in [demo](demo).

## Environment

| Variable | Default | Use |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./prepwise.db` | SQLite file or `mysql://user:password@host:3306/prepwise`. URL-encode credentials. |
| `LLM_PROVIDER` | `demo` | Set `openai` or `openrouter` to enable external AI. |
| `LLM_API_KEY` | Empty | Configure a key for the selected provider in the server environment. |
| `LLM_MODEL` | Empty | Use a model ID from your provider that supports JSON object responses. |
| `LLM_CREDENTIALS_SECRET` | Empty | Stable, random server secret for encrypting personal workspace keys. If empty, Prepwise derives the encryption key from `LLM_API_KEY`. |
| `OPENAI_MODEL` | `gpt-5.4-mini` | Model for personal OpenAI keys. |
| `ANTHROPIC_MODEL` | `claude-sonnet-5-5` | Model for personal Claude keys. |
| `LLM_TIMEOUT_SECONDS` | `45` | Per-request timeout for structured AI calls. |
| `LLM_ATTEMPTS` | `2` | Limit for transient failures and invalid structured responses. |
| `PRACTICE_BENCHMARK` | `70` | Threshold out of 100 for a full mock with at least six scored primary answers. |
| `ENABLE_WHISPER` | `false` | Enable local speech transcription. |
| `WHISPER_MODEL` | `base` | faster-whisper model name or an existing local model directory. |
| `ALLOWED_ORIGINS` | Local Vite origins | Credentialed CORS allowlist, comma-separated. |

### Personal API keys and OpenRouter fallback

Users can save one [OpenAI API key](https://platform.openai.com/api-keys) or [Claude Developer API key](https://platform.claude.com/docs/en/get-api-key) per personal workspace and replace or remove it at any time. Prepwise tries that provider first after the user enables external text processing. With `LLM_PROVIDER=openrouter`, `LLM_API_KEY` and `LLM_MODEL` configured, Prepwise uses the server's OpenRouter connection when the workspace has no key or the personal provider fails.

Keep `LLM_CREDENTIALS_SECRET` stable if you rotate the server API key. To enable personal keys on a server without a provider key, set `LLM_CREDENTIALS_SECRET` to a random value such as the output of `python -c "import secrets; print(secrets.token_urlsafe(32))"`. If the effective encryption secret changes, users need to re-enter their personal keys. Restart the backend after editing `.env`.

Extraction sends entered or extracted document text. Later calls send the relevant confirmed profile details, reflections, submitted answers or plan requests for each operation. API keys are stored encrypted and sent only to their own provider for authentication. Audio is processed locally. The synthetic demo works without credentials.

## Configure voice practice

```powershell
.venv\Scripts\python -m pip install -r backend/requirements-voice.txt
```

If the virtual environment was created with uv and has no pip, use `uv pip install --python .venv/Scripts/python.exe -r backend/requirements-voice.txt` instead.

Set `ENABLE_WHISPER=true`, optionally set `WHISPER_MODEL=tiny` for a lighter CPU model, and restart the backend. First use of a model name downloads its weights. PyAV supplies the FFmpeg decoding libraries, so a separate FFmpeg command is generally unnecessary. The browser needs localhost or another secure context and requests permission only when recording starts. The recording is temporary. Review or edit the transcript before submitting and switch to text as needed. [faster-whisper setup](https://github.com/SYSTRAN/faster-whisper#requirements)

## Optional MySQL stack

Set environment variables `MYSQL_ROOT_PASSWORD` and `MYSQL_PASSWORD` to alphanumeric values in `.env`, then run `docker compose up --build`. The application is at [localhost port 8080](http://localhost:8080). MySQL and the API are internal to the Compose network. The base container omits the optional faster-whisper package.

## Checks

Run the backend checks from the repository root.

```powershell
.venv\Scripts\python -m pip install -r backend/requirements-dev.txt
.venv\Scripts\python -m ruff check backend
.venv\Scripts\python -m pytest backend/tests -q
cd frontend
npm run typecheck
npm run lint
npm run build
npx playwright install chromium
npm run test:e2e
```

The browser suite starts isolated services on ports 8010 and 5180 and uses its own SQLite file. Set `PREPWISE_BROWSER_CHANNEL=chrome` to use installed Chrome instead of the downloaded Chromium. Set `TEST_MYSQL_URL` to a dedicated test database to include the optional MySQL repository test. Browser screenshots and reports are in the ignored `frontend/test-results` directory.

## Code and coursework materials

| Location | Contents |
| --- | --- |
| `frontend/src` | React, TypeScript, Tailwind and CSS interface |
| `backend/app` | FastAPI routes, SQL repository, bank, rules, provider and local speech adapter |
| `backend/tests` and `frontend/e2e` | Python unit/integration and Playwright workflows |
| [System architecture](docs/SYSTEM_ARCHITECTURE.md) | Human-visible flow, implementation diagrams, schema and scoring |
| [Implementation report](docs/IMPLEMENTATION_REPORT.md) | Inherited implementation, delivery decisions and verification |
| [Study scenario](docs/STUDY_SCENARIO.md) | Think-aloud walkthrough with fictional material |

## Operational limits

Prepwise is a local coursework application. Each browser has an opaque, HttpOnly cookie for its workspace. Account sign-in, cross-device recovery, automatic retention cleanup and application-layer encryption are outside the implementation. Uploaded documents need extractable text, and image-only PDFs require a manual paste or transcription. AI evidence and the practice benchmark support coaching. Actual interview outcomes depend on additional factors and are outside the benchmark’s scope.
