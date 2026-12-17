from datetime import date
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request

from . import db
from .bank import SKILLS
from .config import get_settings
from .learning_interview import (
    COUNTS,
    build_report,
    choose_questions,
    compact_profile,
    expired,
    follow_up,
    new_session,
    now,
    public_session,
    question_options,
    review_interview,
    save_turn,
    stop,
)
from .learning_models import (
    ActivityDraft,
    ActivityFeedback,
    ConfirmProfile,
    Correction,
    ExtractionRequest,
    Operation,
    PlanCommand,
    PlanResponse,
    ProposalEdit,
    SelfReport,
    StartInterview,
    TaskEdit,
    TaskRecommendations,
    TopicChange,
    TurnRequest,
)
from .learning_plan import (
    RESOURCES,
    PlanError,
    activity_choices,
    adaptation,
    can_place,
    days_left,
    deadline,
    estimates,
    local_command,
    local_recommendations,
    progress,
    propose_changes,
    ranked_skills,
    schedule,
    suggested_task,
    task_key,
    task_public,
    validate_task,
    validate_recommendations,
)
from .learning_profile import SELF_QUESTIONS, clean_documents, extract_profile, initial_state, verify_claims
from .llm_credentials import LLMKeyUpdate, credential_cipher
from .provider import ProviderError, configured_providers, read_context, server_provider, structured
from .transcription import valid_receipt
from .workspace import workspace

router = APIRouter(prefix='/api/learning')


def state_context(context=Depends(workspace)):
    key, data = context
    if 'learning' not in data:
        data = db.mutate_workspace(
            key, lambda current: current.setdefault('learning', initial_state(current))
        )
    return key, data['learning']


def public(state):
    settings = get_settings()
    providers = configured_providers(settings, state) if not state['synthetic'] else []
    server = server_provider(settings)
    observations = {item['id']: item for item in state['observations']}
    return {
        'version': state['version'],
        **{
            key: state[key]
            for key in (
                'synthetic',
                'candidate',
                'documents',
                'claims',
                'confirmed',
                'self_report',
                'excluded_topics',
                'generated',
                'corrections',
            )
        },
        'tasks': [task_public(task, observations) for task in state['tasks']],
        'interviews': [public_session(item) for item in state['interviews']],
        'activities': state['activities'],
        'skills': estimates(state),
        'progress': progress(state),
        'self_questions': SELF_QUESTIONS,
        'proposals': [
            {
                **{key: item[key] for key in ('id', 'origin', 'session_id', 'message', 'preview')},
                'editable': item['origin'] == 'adaptation'
                and any(op['action'] == 'add' for op in item['operations']),
            }
            for item in state['proposals']
            if item['status'] == 'pending' and item['base_version'] == state['plan_version']
        ],
        'revisions': state['revisions'][:25],
        'days_left': days_left(state),
        'deadline': deadline(state).isoformat(),
        'today': date.today().isoformat(),
        'provider': providers[0].name if providers else 'demo',
        'ai_configured': bool(providers),
        'personal_provider': (state.get('llm_key') or {}).get('provider'),
        'personal_key_available': bool(providers and providers[0].personal),
        'openrouter_available': bool(server and server.name == 'openrouter'),
        'key_storage_enabled': bool(settings.llm_credentials_secret or settings.llm_api_key),
        'voice_enabled': settings.enable_whisper,
    }


def mutate(context, callback):
    workspace_id, requested = context

    def apply(data):
        state = data.get('learning')
        if not state or state['identity'] != requested['identity']:
            raise HTTPException(409, 'This workspace has changed. Reload and try again.')
        callback(state, data)
        state['version'] += 1

    return db.mutate_workspace(workspace_id, apply)['learning']


def session_by_id(state, session_id):
    session = next((s for s in state['interviews'] if s['id'] == session_id), None)
    if not session:
        raise HTTPException(404, 'Interview not found in this workspace.')
    return session


def task_by_id(state, task_id):
    task = next((t for t in state['tasks'] if t['id'] == task_id), None)
    if not task:
        raise HTTPException(404, 'Activity not found in this workspace.')
    return task


def check_profile(state):
    if not state['confirmed']:
        raise HTTPException(409, 'Confirm your candidate profile first.')


def require_profile_version(current, original):
    if current['profile_version'] != original['profile_version']:
        raise HTTPException(409, 'Your profile has changed. Please try this action again.')


def plan_revision(state, label, changes):
    state['plan_version'] += 1
    for proposal in state['proposals']:
        if proposal['status'] == 'pending':
            proposal['status'] = 'stale'
    state['revisions'].insert(
        0,
        {
            'id': uuid4().hex,
            'date': now().isoformat(),
            'label': label,
            'changes': changes,
        },
    )


def queue_proposal(state, message, operations, bank, origin, session_id=None):
    if not operations:
        return None
    _, preview = propose_changes(state, operations, bank)
    state['proposals'] = [
        p
        for p in state['proposals']
        if p['status'] == 'pending' and p['base_version'] == state['plan_version']
    ][-9:]
    proposal = {
        'id': uuid4().hex,
        'origin': origin,
        'session_id': session_id,
        'message': message,
        'preview': preview,
        'operations': [op.model_dump(mode='json') for op in operations],
        'base_version': state['plan_version'],
        'status': 'pending',
    }
    state['proposals'].append(proposal)
    return proposal


def get_mode(candidate, state):
    try:
        return read_context(candidate, state['synthetic'], state)
    except ProviderError as exc:
        raise HTTPException(503, str(exc)) from exc


def session_mode(session, state):
    if session['source'] == 'ai' and get_mode(state['candidate'], state) != 'ai':
        raise HTTPException(
            409,
            'External text sharing is off. You can keep this transcript and finish with a private checklist.',
        )
    return session['source']


@router.get('')
def get_learning(context=Depends(state_context)):
    return public(context[1])


@router.put('/settings/llm-key')
async def save_llm_key(request: Request, context=Depends(state_context)):
    if context[1]['synthetic']:
        raise HTTPException(403, 'API keys are available in personal workspaces.')
    try:
        update = LLMKeyUpdate.model_validate(await request.json())
    except ValueError:
        # The default request validation response can include the rejected input.
        raise HTTPException(422, 'Choose OpenAI or Claude and enter a valid API key.') from None
    cipher = credential_cipher(get_settings())
    if cipher is None:
        raise HTTPException(503, 'This server has not enabled API key storage.')
    token = cipher.encrypt(update.api_key.encode()).decode()

    def apply(state, _):
        state['llm_key'] = {'provider': update.provider, 'token': token}

    return public(mutate(context, apply))


@router.delete('/settings/llm-key')
def remove_llm_key(context=Depends(state_context)):
    if context[1]['synthetic']:
        raise HTTPException(403, 'API keys are available in personal workspaces.')

    def apply(state, _):
        state.pop('llm_key', None)

    return public(mutate(context, apply))


@router.get('/bank')
def bank(context=Depends(state_context)):
    return {
        'questions': list(db.read_questions().values()),
        'skills': list(SKILLS.values()),
        'resources': RESOURCES,
    }


@router.post('/profile/extract')
async def extract(request: ExtractionRequest, context=Depends(state_context)):
    state = context[1]
    mode = get_mode(request.candidate.model_dump(), state)
    try:
        result = await extract_profile(request.candidate, request.documents, mode, state=state)
    except ProviderError:
        mode = 'private'
        result = await extract_profile(request.candidate, request.documents, mode)
    return {**result.model_dump(), 'source': mode, 'documents': request.documents.model_dump()}


@router.put('/profile')
def confirm(request: ConfirmProfile, context=Depends(state_context)):
    if request.candidate.interview_date and (
        request.candidate.interview_date - date.today()
    ).days not in range(181):
        raise HTTPException(
            422, 'Choose an interview date from today through the next 180 days, or choose an unknown date.'
        )
    clean_documents(request.documents)
    try:
        verify_claims(request.claims, request.documents, confirm=True)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    def apply(state, data):
        candidate = request.candidate.model_dump(mode='json')
        if state['synthetic']:
            candidate['consent_ai'] = False
        candidate['focus'] = list(dict.fromkeys(candidate['focus']))
        old_candidate = state['candidate']
        if (
            not state['confirmed']
            or old_candidate['interview_date'] != candidate['interview_date']
            or (old_candidate['horizon_days'] != candidate['horizon_days'])
        ):
            state['plan_start'] = date.today().isoformat()
        old_claims = state['claims']
        state['candidate'] = candidate
        state['claims'] = [claim.model_dump() for claim in request.claims]
        state['documents'] = request.documents.model_dump()
        state['confirmed'] = True
        state['profile_version'] += 1
        if state['generated']:
            if old_claims != state['claims']:
                for task in state['tasks']:
                    task['requirement_indices'] = []
            plan_revision(
                state, 'Profile updated', ['Saved your confirmed profile and preparation preferences.']
            )

    return public(mutate(context, apply))


@router.delete('/documents/{kind}')
def delete_document(kind: str, context=Depends(state_context)):
    if kind not in ('cv', 'job_description', 'cover_letter', 'manual'):
        raise HTTPException(404, 'Document not found.')

    def apply(state, data):
        state['documents'][kind] = '' if kind == 'manual' else None
        source = 'user' if kind == 'manual' else kind
        state['claims'] = [claim for claim in state['claims'] if claim['source'] != source]
        state['profile_version'] += 1
        for task in state['tasks']:
            task['requirement_indices'] = []
        if kind in ('cv', 'job_description'):
            data['profile'][kind] = ''
        plan_revision(state, 'Document removed', ['Removed the source and its linked profile claims.'])

    return public(mutate(context, apply))


@router.put('/self-report')
def save_self_report(report: SelfReport, context=Depends(state_context)):
    def apply(state, _):
        check_profile(state)
        state['self_report'] = report.model_dump()
        state['profile_version'] += 1

    return public(mutate(context, apply))


@router.post('/interviews')
async def start_interview(start: StartInterview, context=Depends(state_context)):
    state = context[1]
    check_profile(state)
    if start.mode == 'diagnostic' and not state['self_report']:
        raise HTTPException(409, 'Complete the five self-assessment prompts first.')
    if start.mode == 'custom' and not start.skill_ids and not start.question_id:
        raise HTTPException(422, 'Choose at least one skill or a practice question.')
    bank = db.read_questions()
    if start.question_id and (start.question_id not in bank or start.mode != 'custom'):
        raise HTTPException(422, 'Choose a question from the bank for focused practice.')
    if start.task_id:
        task = task_by_id(state, start.task_id)
        if (
            task['kind'] == 'full'
            and start.mode != 'full'
            or task.get('question_id') not in (None, start.question_id)
        ):
            raise HTTPException(422, 'Choose a practice session matching the activity.')
    existing = next(
        (
            s
            for s in state['interviews']
            if s['status'] != 'completed'
            and (s['mode'] == 'diagnostic' if start.mode == 'diagnostic' else s['mode'] != 'diagnostic')
        ),
        None,
    )
    if existing:
        if (start.task_id and existing['task_id'] != start.task_id) or (
            start.question_id
            and start.question_id not in {question['id'] for question in existing['questions']}
        ):
            raise HTTPException(
                409, 'Another interview is in progress. Resume or end it before starting this activity.'
            )
        return {'workspace': public(state), 'session': public_session(existing)}
    if start.mode == 'diagnostic':
        done = next(
            (s for s in state['interviews'] if s['mode'] == 'diagnostic' and s['status'] == 'completed'), None
        )
        if done and (done['report']['scored_questions'] or done['source'] == 'private'):
            return {'workspace': public(state), 'session': public_session(done)}
    mode = get_mode(state['candidate'], state)
    options = question_options(state, bank, start.mode, start.skill_ids, start.question_id)
    if not options:
        raise HTTPException(422, 'There are no questions for that selection. Choose a different topic.')
    count = min(COUNTS[start.mode], len(options))
    try:
        questions, rationale = await choose_questions(state, options, start.mode, mode, count)
    except ProviderError as exc:
        raise HTTPException(503, str(exc)) from exc
    created = new_session(start, questions, rationale, mode)

    def apply(current, _):
        require_profile_version(current, state)
        if not any(
            s['status'] != 'completed' and ((s['mode'] == 'diagnostic') == (start.mode == 'diagnostic'))
            for s in current['interviews']
        ):
            current['interviews'].insert(0, created)

    updated = mutate(context, apply)
    active = next(
        s
        for s in updated['interviews']
        if s['status'] != 'completed' and ((s['mode'] == 'diagnostic') == (start.mode == 'diagnostic'))
    )
    return {'workspace': public(updated), 'session': public_session(active)}


@router.get('/interviews/{session_id}')
def get_interview(session_id: str, context=Depends(state_context)):
    return public_session(session_by_id(context[1], session_id))


@router.post('/interviews/{session_id}/turn')
async def answer_turn(session_id: str, turn: TurnRequest, context=Depends(state_context)):
    state = context[1]
    current = session_by_id(state, session_id)
    if any(t['id'] == turn.prompt_id for t in current['turns']):
        return public_session(current)
    if current['status'] != 'active' or current['prompt']['id'] != turn.prompt_id:
        raise HTTPException(409, 'This question has already changed. Resume the latest turn.')
    if turn.speech and not valid_receipt(context[0], turn.speech.model_dump(), turn.speech_receipt):
        raise HTTPException(422, 'Speech statistics must come from local transcription.')
    in_time = not expired(current)
    followup = None
    if in_time and turn.answer:
        session_mode(current, state)
        try:
            followup = await follow_up(current, turn.answer, state)
        except ProviderError as exc:
            raise HTTPException(503, str(exc)) from exc

    def apply(updated, _):
        item = session_by_id(updated, session_id)
        if any(t['id'] == turn.prompt_id for t in item['turns']):
            return
        if item['status'] != 'active' or item['prompt']['id'] != turn.prompt_id:
            raise HTTPException(409, 'This question has already changed. Resume the latest turn.')
        if not in_time:
            stop(item)
        else:
            save_turn(item, turn, followup)

    updated = mutate(context, apply)
    return public_session(session_by_id(updated, session_id))


@router.post('/interviews/{session_id}/end')
def end_interview(session_id: str, context=Depends(state_context)):
    updated = mutate(context, lambda state, _: stop(session_by_id(state, session_id)))
    return public_session(session_by_id(updated, session_id))


@router.post('/interviews/{session_id}/finish')
async def finish_interview(session_id: str, private: bool = False, context=Depends(state_context)):
    current = context[1]
    session = session_by_id(current, session_id)
    if session['status'] == 'completed':
        return public(current)
    if session['status'] == 'active' and expired(session):
        current = mutate(context, lambda state, _: stop(session_by_id(state, session_id)))
        session = session_by_id(current, session_id)
    if session['status'] != 'ready':
        raise HTTPException(409, 'End the interview before generating feedback.')
    if private:
        session = {**session, 'source': 'private'}
    else:
        session_mode(session, current)
    try:
        review = await review_interview(current, session)
    except ProviderError as exc:
        raise HTTPException(503, str(exc)) from exc
    report, observations = build_report(session, review, get_settings().practice_benchmark)
    bank = db.read_questions()

    def apply(state, _):
        item = session_by_id(state, session_id)
        if item['status'] == 'completed':
            return
        previous = {skill['id']: skill['score'] for skill in estimates(state)}
        item.update(status='completed', report=report, source=session['source'])
        state['observations'].extend(observations)
        updated = {skill['id']: skill for skill in estimates(state)}
        report['skills'] = [
            {**{key: updated[sid][key] for key in ('id', 'score', 'samples')}, 'previous': previous[sid]}
            for sid in report['skill_ids']
        ]
        task = next((t for t in state['tasks'] if t['id'] == item['task_id']), None)
        changes = []
        if (
            task
            and public_session(item)['questions_answered'] >= len(item['questions'])
            and not task['completed']
        ):
            task['completed'] = True
            changes.append(f'Completed {task["title"]}.')
        if observations or changes:
            plan_revision(
                state, 'Interview evidence updated', changes or ['Saved evidence from the latest interview.']
            )
        if observations and state['generated'] and item['mode'] != 'diagnostic':
            message, operations = adaptation(state, bank, item)
            if operations:
                queue_proposal(state, message, operations, bank, 'adaptation', item['id'])

    return public(mutate(context, apply))


@router.post('/interviews/{session_id}/adapt')
def refresh_adaptation(session_id: str, context=Depends(state_context)):
    bank = db.read_questions()

    def apply(state, _):
        session = session_by_id(state, session_id)
        if not state['generated'] or session['mode'] == 'diagnostic' or session['status'] != 'completed':
            raise HTTPException(409, 'Complete a practice interview and generate a plan first.')
        message, operations = adaptation(state, bank, session)
        if not operations:
            raise HTTPException(422, 'No additional activity fits this evidence and your current plan.')
        if not any(
            p['origin'] == 'adaptation'
            and p['session_id'] == session_id
            and p['status'] == 'pending'
            and p['base_version'] == state['plan_version']
            for p in state['proposals']
        ):
            queue_proposal(state, message, operations, bank, 'adaptation', session_id)

    return public(mutate(context, apply))


@router.delete('/interviews/{session_id}')
def delete_interview(session_id: str, context=Depends(state_context)):
    def apply(state, _):
        item = session_by_id(state, session_id)
        state['interviews'].remove(item)
        removed = {o['id'] for o in state['observations'] if o['session_id'] == session_id}
        state['observations'] = [o for o in state['observations'] if o['id'] not in removed]
        state['corrections'] = [c for c in state['corrections'] if c['observation_id'] not in removed]
        for task in state['tasks']:
            task['evidence_ids'] = [o for o in task['evidence_ids'] if o not in removed]
        # Historical estimates on later reports can depend on the removed observations.
        for session in state['interviews']:
            if session['report']:
                session['report']['skills'] = []
        plan_revision(
            state, 'Interview deleted', ['Removed the transcript and recalculated current skill estimates.']
        )

    return public(mutate(context, apply))


@router.post('/corrections')
def correct_observation(correction: Correction, context=Depends(state_context)):
    def apply(state, _):
        if not any(o['id'] == correction.observation_id for o in state['observations']):
            raise HTTPException(404, 'Observation not found.')
        state['corrections'] = [
            c for c in state['corrections'] if c['observation_id'] != correction.observation_id
        ]
        state['corrections'].append({**correction.model_dump(), 'date': now().isoformat()})
        for task in state['tasks']:
            task['evidence_ids'] = [o for o in task['evidence_ids'] if o != correction.observation_id]
        plan_revision(
            state, 'Assessment challenged', ['Excluded the disputed evidence from current skill estimates.']
        )

    return public(mutate(context, apply))


def plan_context(state, bank):
    return {
        'profile': compact_profile(state),
        'self_report': state['self_report'],
        'skills': [
            {
                **{key: skill[key] for key in ('id', 'name', 'score', 'confidence', 'status')},
                'evidence': [
                    {key: item[key] for key in ('id', 'excerpt', 'improvement')}
                    for item in skill['evidence'][:1]
                ],
            }
            for skill in ranked_skills(state)
        ],
        'excluded_topics': state['excluded_topics'],
        'available_minutes_per_day': state['candidate']['minutes_per_day'],
        'today': date.today().isoformat(),
        'deadline': deadline(state).isoformat(),
        'question_options': activity_choices(bank)[:70],
        'resources': {rid: item['title'] for rid, item in RESOURCES.items()},
    }


@router.post('/plan/generate')
async def generate_plan(regenerate: bool = False, context=Depends(state_context)):
    state = context[1]
    check_profile(state)
    if state['generated'] and not regenerate:
        return public(state)
    if not any(s['mode'] == 'diagnostic' and s['status'] == 'completed' for s in state['interviews']):
        raise HTTPException(409, 'Complete your diagnostic interview and review the summary first.')
    if days_left(state) <= 0:
        raise HTTPException(
            422, 'Your preparation window has ended. Update the interview date or preparation period.'
        )
    bank = db.read_questions()
    mode = get_mode(state['candidate'], state)

    def validate(result):
        validate_recommendations(result, state, bank)

    try:
        if mode == 'ai':
            result = await structured('tasks', TaskRecommendations, plan_context(state, bank), validate, state=state)
            drafts = result.tasks
        else:
            drafts = local_recommendations(state, bank)
            for task in drafts:
                validate_task(task, state, bank)
    except ProviderError as exc:
        raise HTTPException(503, str(exc)) from exc
    except PlanError as exc:
        raise HTTPException(422, str(exc)) from exc

    def apply(current, _):
        require_profile_version(current, state)
        if current['generated'] and not regenerate:
            return
        if current['plan_version'] != state['plan_version']:
            raise HTTPException(409, 'The plan changed while activities were being prepared. Try again.')
        preserved = [t for t in current['tasks'] if t['completed'] or t['pinned']]
        tasks = schedule(drafts, current, preserved)
        if not tasks:
            raise HTTPException(
                422,
                'No tasks fit the current topics and time budget. Adjust your priorities or availability.',
            )
        if regenerate and current['generated']:
            old_ids = {t['id'] for t in current['tasks']}
            new_ids = {t['id'] for t in tasks}
            preview = [
                f'Remove {t["title"]} from {t["date"]}.' for t in current['tasks'] if t['id'] not in new_ids
            ]
            preview += [
                f'Add {t["title"]} on {t["date"]} ({t["minutes"]} minutes).'
                for t in tasks
                if t['id'] not in old_ids
            ]
            if not preview:
                raise HTTPException(422, 'Your current activities already fit these preparation priorities.')
            current['proposals'] = [p for p in current['proposals'] if p['origin'] != 'regeneration']
            current['proposals'].append(
                {
                    'id': uuid4().hex,
                    'origin': 'regeneration',
                    'session_id': None,
                    'message': 'Review a revised schedule. Completed and pinned activities are preserved.',
                    'preview': preview,
                    'operations': [],
                    'replacement': tasks,
                    'preview_day': date.today().isoformat(),
                    'base_version': current['plan_version'],
                    'status': 'pending',
                }
            )
            return
        current['tasks'] = tasks
        current['generated'] = True
        plan_revision(
            current,
            'Plan revised' if regenerate else 'Plan created',
            [f'Scheduled {len(tasks) - len(preserved)} activities and preserved {len(preserved)}.'],
        )

    return public(mutate(context, apply))


@router.patch('/tasks/{task_id}')
def edit_task(task_id: str, edit: TaskEdit, context=Depends(state_context)):
    def apply(state, _):
        task = task_by_id(state, task_id)
        changes = []
        if edit.irrelevant:
            if task['completed'] or task['pinned']:
                raise HTTPException(
                    422, 'Unpin this activity before removing it. Completed activities are preserved.'
                )
            state['tasks'].remove(task)
            rejected = state.setdefault('rejected_tasks', [])
            if task_key(task) not in rejected:
                rejected.append(task_key(task))
            state['activities'].pop(task_id, None)
            changes.append(f'Removed {task["title"]}.')
        else:
            if edit.day:
                others = [t for t in state['tasks'] if t['id'] != task_id]
                if task['completed'] or not can_place(state, edit.day.isoformat(), task['minutes'], others):
                    raise HTTPException(
                        422, 'Choose a day before the interview that fits your preparation time.'
                    )
                task['date'] = edit.day.isoformat()
                changes.append(f'Moved {task["title"]} to {task["date"]}.')
            for key in ('completed', 'pinned', 'priority'):
                value = getattr(edit, key)
                if value is not None and task[key] != value:
                    task[key] = value
                    label = {'completed': 'Completion', 'pinned': 'Pin', 'priority': 'Priority'}[key]
                    changes.append(f'{label} updated for {task["title"]}.')
        if changes:
            plan_revision(state, 'Activity edited', changes)

    return public(mutate(context, apply))


@router.post('/plan/topics')
def propose_topic(topic: TopicChange, context=Depends(state_context)):
    bank = db.read_questions()

    def apply(state, _):
        check_profile(state)
        if not state['generated']:
            raise HTTPException(409, 'Generate your plan before changing its topics.')
        operations = [
            Operation(action='add_topic' if topic.enabled else 'remove_topic', skill_id=topic.skill_id)
        ]
        matching = [t for t in state['tasks'] if topic.skill_id in t['skill_ids'] and not t['completed']]
        if topic.enabled and not matching:
            draft = suggested_task(topic.skill_id, state)
            if len(schedule([draft], state, state['tasks'])) > len(state['tasks']):
                operations.append(Operation(action='add', task=draft))
        if not topic.enabled:
            operations.extend(
                Operation(action='remove', task_id=t['id']) for t in matching if not t['pinned']
            )
        queue_proposal(
            state, 'Review how this priority change affects your current plan.', operations[:8], bank, 'topic'
        )

    try:
        return public(mutate(context, apply))
    except PlanError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.patch('/plan/budget/{minutes}')
def propose_budget(minutes: int, context=Depends(state_context)):
    if not 5 <= minutes <= 120:
        raise HTTPException(422, 'Choose between 5 and 120 minutes.')
    if minutes == context[1]['candidate']['minutes_per_day']:
        return public(context[1])
    bank = db.read_questions()

    def apply(state, _):
        queue_proposal(
            state,
            'Review your new daily preparation time.',
            [Operation(action='budget', minutes_per_day=minutes)],
            bank,
            'budget',
        )

    try:
        return public(mutate(context, apply))
    except PlanError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post('/plan/assistant')
async def assistant(command: PlanCommand, context=Depends(state_context)):
    state = context[1]
    check_profile(state)
    if not state['generated']:
        raise HTTPException(409, 'Generate your plan before using the plan assistant.')
    mode = get_mode(state['candidate'], state)
    bank = db.read_questions()
    try:
        if mode == 'ai':
            result = await structured(
                'assistant',
                PlanResponse,
                {
                    **plan_context(state, bank),
                    'request': command.message,
                    'tasks': state['tasks'][:35],
                },
                lambda result: propose_changes(state, result.operations, bank),
                state=state,
            )
            message, operations = result.message, result.operations
        else:
            message, operations = local_command(state, command.message, bank)
        if not operations:
            return {'message': message, 'workspace': public(state)}

        def apply(current, _):
            if current['plan_version'] != state['plan_version']:
                raise HTTPException(409, 'Your plan changed. Send your request again.')
            queue_proposal(current, message, operations, bank, 'assistant')

        return {'message': message, 'workspace': public(mutate(context, apply))}
    except ProviderError as exc:
        raise HTTPException(503, str(exc)) from exc
    except PlanError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post('/plan/proposals/{proposal_id}/{decision}')
def decide(proposal_id: str, decision: str, context=Depends(state_context)):
    if decision not in ('approve', 'dismiss'):
        raise HTTPException(404, 'Unknown proposal decision.')
    bank = db.read_questions()

    def apply(state, _):
        item = next((p for p in state['proposals'] if p['id'] == proposal_id), None)
        if not item:
            raise HTTPException(404, 'Proposal not found.')
        status = 'approved' if decision == 'approve' else 'dismissed'
        if item['status'] == status:
            return
        if item['status'] != 'pending' or item['base_version'] != state['plan_version']:
            raise HTTPException(409, 'This proposal is out of date. Request a new preview.')
        if decision == 'dismiss':
            item['status'] = status
            return
        if item['origin'] == 'regeneration':
            if item['preview_day'] != date.today().isoformat():
                raise HTTPException(
                    409, 'The schedule has changed since the preview. Request a new revision.'
                )
            state['tasks'] = item['replacement']
            item['status'] = status
            plan_revision(state, 'Revised schedule approved', item['preview'])
            return
        revised, changes = propose_changes(
            state, [Operation.model_validate(op) for op in item['operations']], bank
        )
        if item['preview'] != changes:
            raise HTTPException(409, 'The schedule has changed since the preview. Request the change again.')
        if revised['candidate'] != state['candidate']:
            state['profile_version'] += 1
        for key in ('tasks', 'candidate', 'excluded_topics'):
            state[key] = revised[key]
        item['status'] = status
        plan_revision(state, 'Proposal approved', changes)

    try:
        return public(mutate(context, apply))
    except PlanError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.patch('/plan/proposals/{proposal_id}')
def edit_proposal(proposal_id: str, edit: ProposalEdit, context=Depends(state_context)):
    bank = db.read_questions()

    def apply(state, _):
        item = next((p for p in state['proposals'] if p['id'] == proposal_id), None)
        if not item or item['status'] != 'pending' or item['base_version'] != state['plan_version']:
            raise HTTPException(409, 'This proposal is out of date. Request a new preview.')
        addition = next((op for op in item['operations'] if op['action'] == 'add'), None)
        if item['origin'] != 'adaptation' or not addition:
            raise HTTPException(422, 'This proposal has no scheduled activity to edit.')
        if edit.day:
            addition['day'] = edit.day.isoformat()
        if edit.priority:
            addition['task']['priority'] = edit.priority
        _, item['preview'] = propose_changes(
            state, [Operation.model_validate(op) for op in item['operations']], bank
        )

    try:
        return public(mutate(context, apply))
    except PlanError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.put('/activities/{task_id}')
async def save_activity(task_id: str, request: ActivityDraft, context=Depends(state_context)):
    state = context[1]
    task = task_by_id(state, task_id)
    allowed = (
        {'situation', 'task', 'action', 'result', 'reflection'} if task['kind'] == 'star' else {'answer'}
    )
    if not request.fields.keys() <= allowed:
        raise HTTPException(422, 'Use the fields shown in the activity.')
    required = {'situation', 'task', 'action', 'result'} if task['kind'] == 'star' else {'answer'}
    if (request.review or request.complete) and not all(
        request.fields.get(key, '').strip() for key in required
    ):
        raise HTTPException(422, 'Complete the activity fields before reviewing or marking it done.')
    suggestions = []
    if request.review:
        mode = get_mode(state['candidate'], state)
        if mode == 'ai':
            try:
                result = await structured(
                    'activity',
                    ActivityFeedback,
                    {
                        'title': task['title'],
                        'criteria': task['criteria'],
                        'draft': request.fields,
                        'question': db.read_questions().get(task['question_id'])
                        if task['question_id']
                        else None,
                    },
                    state=state,
                )
                suggestions = result.suggestions
            except ProviderError as exc:
                raise HTTPException(503, str(exc)) from exc
        else:
            question = db.read_questions().get(task['question_id']) if task['question_id'] else None
            suggestions = (
                [question['expected']]
                if question
                else [
                    'Which detail best shows what you personally did?',
                    'What real outcome could you include, and how do you know it happened?',
                ]
            )

    def apply(current, _):
        current_task = task_by_id(current, task_id)
        current['activities'][task_id] = {
            'fields': request.fields,
            'suggestions': suggestions,
            'updated_at': now().isoformat(),
        }
        if request.complete and not current_task['completed']:
            current_task['completed'] = True
            plan_revision(current, 'Activity completed', [f'Completed {current_task["title"]}.'])

    return public(mutate(context, apply))


@router.delete('')
def reset_learning(context=Depends(state_context)):
    # Reset the active cookie workspace only, including inherited personal data.
    from .planner import new_workspace

    original = context[1]

    def reset(data):
        current = data.get('learning', {})
        if current.get('identity') != original['identity']:
            raise HTTPException(409, 'This workspace has already changed.')
        data.clear()
        data.update(new_workspace())
        data['synthetic_workspace'] = current['synthetic']
        data['learning'] = {**initial_state(data), 'version': current['version'] + 1}

    return public(db.mutate_workspace(context[0], reset)['learning'])
