from collections import defaultdict
from copy import deepcopy
from datetime import date, timedelta
import json
from uuid import uuid4

from .bank import SKILLS
from .learning_models import Operation, TaskDraft
from .provider import WorkflowValidationError

PRIORITY = {'high': 0, 'medium': 1, 'low': 2}
RESOURCES = {
    'mdn-javascript': {
        'title': 'MDN JavaScript guide',
        'url': 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide',
    },
    'python-collections': {
        'title': 'Python collections documentation',
        'url': 'https://docs.python.org/3/library/collections.html',
    },
    'postgres-transactions': {
        'title': 'PostgreSQL tutorial on transactions',
        'url': 'https://www.postgresql.org/docs/current/tutorial-transactions.html',
    },
}
ACTIVITIES = {
    'behavioural': (
        'Practise a behavioural answer',
        'Use one real experience and describe your own actions.',
        'Submit a focused answer and review one next step.',
    ),
    'star': (
        'Build a STAR story',
        'Draft the situation, task, your action and the real result.',
        'Save all four STAR sections.',
    ),
    'project': (
        'Explain a project decision',
        'Use one confirmed project and distinguish your work from the team’s.',
        'Submit a focused answer about your contribution or decision.',
    ),
    'review': (
        'Review a technical concept',
        'Read the concept notes and explain the principle in your own words.',
        'Explain the concept and give an example.',
    ),
    'concept': (
        'Answer a technical question',
        'State your assumptions and explain how you reached your answer.',
        'Submit an answer and review its feedback.',
    ),
    'quiz': (
        'Try a retrieval check',
        'Answer a curated concept question from memory before revealing the key points.',
        'Write your explanation and compare it to the concept notes.',
    ),
    'feedback': (
        'Review your latest feedback',
        'Choose one improvement you can try in your next answer.',
        'Record a concrete change to try next time.',
    ),
    'focused': (
        'Start a focused mock interview',
        'Practise a small set of related questions.',
        'Complete the focused interview and review the resulting feedback.',
    ),
    'full': (
        'Run a full mock interview',
        'Practise eight questions in one sitting, then review the feedback.',
        'Complete a full mock and pick one follow-up activity.',
    ),
    'resource': (
        'Read a reference',
        'Read the relevant section and write a short explanation from memory.',
        'Write down one principle and one example.',
    ),
}


class PlanError(WorkflowValidationError):
    pass


def deadline(state, today=None):
    today = today or date.today()
    candidate = state['candidate']
    if candidate['interview_date']:
        return date.fromisoformat(candidate['interview_date'])
    start = date.fromisoformat(state.get('plan_start') or today.isoformat())
    return start + timedelta(days=candidate['horizon_days'])


def days_left(state, today=None):
    today = today or date.today()
    return (deadline(state, today) - today).days


def estimates(state):
    grouped = defaultdict(list)
    disputed = {item['observation_id'] for item in state['corrections']}
    for observation in sorted(state['observations'], key=lambda item: item['created_at']):
        if observation['id'] not in disputed:
            grouped[observation['skill_id']].append(observation)
    results = []
    for sid, skill in SKILLS.items():
        values = grouped[sid]
        by_session = defaultdict(list)
        for item in values:
            by_session[item['session_id']].append(item['score'])
        batches = [sum(scores) / len(scores) for scores in by_session.values()]
        score = batches[0] if batches else None
        previous = None
        for value in batches[1:]:
            previous = score
            score += max(-12, min(12, 0.30 * (value - score)))
        count = len(values)
        results.append(
            {
                **skill,
                'score': round(score) if score is not None else None,
                'previous': round(previous) if previous is not None else None,
                'samples': count,
                'sessions': len(batches),
                'status': 'unassessed' if count == 0 else 'developing' if len(batches) < 3 else 'established',
                'confidence': (state.get('self_report') or {}).get('confidence', {}).get(sid),
                'last_assessed': values[-1]['created_at'] if values else None,
                'evidence': values[-6:][::-1],
            }
        )
    return results


def progress(state, today=None):
    day = (today or date.today()).isoformat()
    tasks = state['tasks']
    current = [t for t in tasks if t['date'] == day]
    return {
        'today_total': len(current),
        'today_completed': sum(t['completed'] for t in current),
        'overall_total': len(tasks),
        'overall_completed': sum(t['completed'] for t in tasks),
        'minutes_remaining': sum(t['minutes'] for t in current if not t['completed']),
        'missed': sum(t['date'] < day and not t['completed'] for t in tasks),
    }


def validate_task(task, state, bank):
    if task.minutes > state['candidate']['minutes_per_day']:
        raise PlanError('An activity exceeds your daily preparation time.')
    if len(set(task.skill_ids)) != len(task.skill_ids):
        raise PlanError('An activity contains duplicate skills.')
    if task.question_id and (
        task.question_id not in bank
        or not set(task.skill_ids).intersection(bank[task.question_id]['skill_ids'])
    ):
        raise PlanError('An activity refers to an unrelated practice question.')
    if task.kind in {'behavioural', 'project', 'concept', 'quiz', 'review'} and not task.question_id:
        raise PlanError('This activity needs a practice question.')
    expected_category = {
        'behavioural': 'Behavioural',
        'project': 'CV & projects',
        'concept': 'Technical',
        'quiz': 'Technical',
        'review': 'Technical',
    }.get(task.kind)
    if expected_category and bank[task.question_id]['category'] != expected_category:
        raise PlanError('The question category must match the activity.')
    if (
        task.resource_id
        and task.resource_id not in RESOURCES
        or task.kind == 'resource'
        and not task.resource_id
    ):
        raise PlanError('This activity needs a resource from the approved catalogue.')
    if task.kind == 'full' and task.minutes < 20:
        raise PlanError('Allow at least 20 minutes for a full mock interview.')
    excluded = {item['observation_id'] for item in state['corrections']}
    evidence = {
        item['id']
        for item in state['observations']
        if item['id'] not in excluded and item['skill_id'] in task.skill_ids
    }
    if not set(task.evidence_ids) <= evidence:
        raise PlanError('An activity refers to missing or unrelated assessment evidence.')
    if any(
        i >= len(state['claims']) or state['claims'][i]['kind'] not in ('requirement', 'responsibility')
        for i in task.requirement_indices
    ):
        raise PlanError('An activity refers to an unknown job requirement.')


def validate_recommendations(result, state, bank):
    failures = []
    for index, task in enumerate(result.tasks):
        try:
            validate_task(task, state, bank)
            if set(task.skill_ids).intersection(state['excluded_topics']):
                raise PlanError('A recommendation uses a topic you removed.')
        except PlanError as exc:
            failures.append(f'tasks[{index}]: {exc}')
    if failures:
        raise PlanError(' '.join(failures))


def suggested_task(skill_id, state, kind='focused', question=None, skill=None):
    title, description, criteria = ACTIVITIES[kind]
    name = SKILLS[skill_id]['name']
    if question and kind in {'behavioural', 'project', 'concept', 'quiz', 'review'}:
        description = question['title']
    evidence = (skill or {}).get('evidence', [])
    reasons = [
        f'You selected {name.lower()} as a priority.'
        if skill_id in state['candidate']['focus']
        else f'This develops {name.lower()} for your {state["candidate"]["role"][:100]} preparation.'
    ]
    if evidence:
        reasons.append(f'Your latest practice estimated this skill at {skill["score"]}/100.')
    matched = next(
        (
            index
            for index, claim in enumerate(state['claims'])
            if claim['kind'] in {'requirement', 'responsibility'}
            and any(word in claim['text'].casefold() for word in _skill_terms(skill_id))
        ),
        None,
    )
    if matched is not None:
        reasons.append('This topic connects to a requirement you confirmed from the job description.')
    minutes = {'full': 30, 'focused': 15, 'star': 10, 'resource': 12}.get(kind, 8)
    return TaskDraft(
        title=f'{title} · {name}',
        description=description,
        skill_ids=[skill_id],
        kind=kind,
        minutes=min(state['candidate']['minutes_per_day'], minutes),
        priority='high' if evidence or skill_id in state['candidate']['focus'] else 'medium',
        criteria=criteria,
        reasons=reasons,
        evidence_ids=[evidence[0]['id']] if evidence else [],
        requirement_indices=[] if matched is None else [matched],
        question_id=question['id'] if question else None,
        resource_id={
            'databases': 'postgres-transactions',
            'programming': 'mdn-javascript',
            'data-structures': 'python-collections',
        }.get(skill_id)
        if kind == 'resource'
        else None,
    )


def _skill_terms(skill_id):
    return {
        'projects': ('project',),
        'individual-contribution': ('ownership', 'contribution'),
        'star': ('communicat', 'behaviour'),
        'teamwork': ('team', 'collaborat'),
        'testing': ('test',),
        'databases': ('sql', 'database'),
        'engineering': ('api', 'review', 'engineering'),
        'debugging': ('debug', 'troubleshoot'),
        'role-knowledge': ('api', 'feature'),
        'system-design': ('design', 'service'),
        'programming': ('python', 'javascript', 'programm'),
        'technical-decisions': ('trade-off', 'decision'),
    }.get(skill_id, (SKILLS[skill_id]['name'].casefold(),))


def ranked_skills(state):
    requirements = ' '.join(
        claim['text'] for claim in state['claims'] if claim['kind'] in ('requirement', 'responsibility')
    ).casefold()
    focus = state['candidate']['focus']
    excluded = state.get('excluded_topics', [])
    report = ' '.join((state.get('self_report') or {}).get('answers', [])).casefold()
    return sorted(
        (s for s in estimates(state) if s['id'] not in excluded),
        key=lambda skill: (
            -(35 if skill['id'] in focus else 0)
            - (18 if any(word in requirements for word in _skill_terms(skill['id'])) else 0)
            - (10 if any(word in report for word in _skill_terms(skill['id'])) else 0)
            - (8 if (skill['confidence'] or 5) <= 2 else 0)
            - ((100 - skill['score']) / 3 if skill['score'] is not None and skill['score'] < 75 else 0),
            list(SKILLS).index(skill['id']),
        ),
    )


def local_recommendations(state, bank, today=None):
    items = []
    day_count = max(0, days_left(state, today))
    limit = min(18, max(3, day_count))
    for skill in ranked_skills(state)[:limit]:
        sid = skill['id']
        question = next((question for question in bank.values() if question['skill_ids'][0] == sid), None)
        kind = (
            'star'
            if sid == 'star'
            else {
                'Behavioural': 'behavioural',
                'CV & projects': 'project',
                'Technical': 'concept',
            }.get(question['category'] if question else '', 'focused')
        )
        if sid == 'testing':
            kind = 'quiz'
        if sid == 'databases':
            kind = 'review'
        items.append(suggested_task(sid, state, kind, question, skill))
    if day_count >= 3 and state['candidate']['minutes_per_day'] >= 20:
        items.append(suggested_task('answer-clarity', state, 'full'))
    return items[:18]


def schedule(drafts, state, preserved=(), today=None):
    today = today or date.today()
    end = deadline(state, today)
    if end <= today:
        return list(preserved)
    days = [(today + timedelta(days=offset)).isoformat() for offset in range((end - today).days)]
    tasks = list(preserved)
    busy = defaultdict(int)
    seen = {task_signature(task) for task in preserved if not task['completed']}
    rejected = set(state.get('rejected_tasks', []))
    for task in preserved:
        busy[task['date']] += task['minutes']
    budget = state['candidate']['minutes_per_day']
    ordered = sorted(drafts, key=lambda d: PRIORITY[d.priority])
    desired_count = min(len(ordered), len(days))
    for index, draft in enumerate(ordered):
        record = draft.model_dump(mode='json')
        signature = task_signature(record)
        if signature in seen or task_key(record) in rejected:
            continue
        target = min(len(days) - 1, index * len(days) // max(1, desired_count))
        options = sorted(range(len(days)), key=lambda slot: (abs(slot - target), slot))
        day = next((days[slot] for slot in options if busy[days[slot]] + draft.minutes <= budget), None)
        if day:
            tasks.append(make_task(draft, day))
            busy[day] += draft.minutes
            seen.add(signature)
    return sorted(tasks, key=lambda t: (t['date'], PRIORITY.get(t['priority'], 1)))


def task_signature(task):
    return task['kind'], task.get('question_id'), tuple(sorted(task['skill_ids']))


def task_key(task):
    return json.dumps(task_signature(task), separators=(',', ':'))


def make_task(draft, day):
    return {
        **draft.model_dump(mode='json'),
        'id': uuid4().hex,
        'date': day,
        'completed': False,
        'pinned': False,
    }


def can_place(state, day, minutes, existing=(), today=None):
    today = today or date.today()
    return today <= date.fromisoformat(day) < deadline(state, today) and (
        sum(t['minutes'] for t in existing if t['date'] == day) + minutes
        <= state['candidate']['minutes_per_day']
    )


def propose_changes(state, operations, bank, today=None):
    today = today or date.today()
    working = deepcopy(state)
    changes = []
    for operation in operations:
        action = operation.action
        if action == 'budget':
            budget = operation.minutes_per_day
            if budget == working['candidate']['minutes_per_day']:
                continue
            working['candidate']['minutes_per_day'] = budget
            changes.append(f'Set daily preparation time to {budget} minutes.')
        elif action in {'add_topic', 'remove_topic'}:
            skill = operation.skill_id
            focus = working['candidate']['focus']
            excluded = working['excluded_topics']
            if action == 'add_topic':
                if skill not in focus:
                    if len(focus) >= 12:
                        raise PlanError('Choose up to 12 priority topics.')
                    focus.append(skill)
                if skill in excluded:
                    excluded.remove(skill)
            else:
                if skill in focus:
                    focus.remove(skill)
                if skill not in excluded:
                    excluded.append(skill)
            changes.append(
                f'{"Prioritise" if action == "add_topic" else "Deprioritise"} {SKILLS[skill]["name"]}.'
            )
        elif action == 'add':
            task = operation.task
            validate_task(task, working, bank)
            if operation.day:
                day = operation.day.isoformat()
                if not can_place(working, day, task.minutes, working['tasks'], today):
                    raise PlanError('That day is outside the preparation window or over your time budget.')
                if task_signature(task.model_dump()) in {
                    task_signature(t) for t in working['tasks'] if not t['completed']
                }:
                    raise PlanError('A matching activity is already on the plan.')
                item = make_task(task, day)
            else:
                result = schedule([task], working, working['tasks'], today)
                item = next(
                    (t for t in result if t['id'] not in {old['id'] for old in working['tasks']}), None
                )
                if not item:
                    raise PlanError(
                        'No date fits this activity, or a matching activity is already on the plan.'
                    )
            working['tasks'].append(item)
            changes.append(
                f'Add {item["title"]} on {item["date"]} ({item["minutes"]} minutes, {item["priority"]} priority).'
            )
        else:
            task = next((task for task in working['tasks'] if task['id'] == operation.task_id), None)
            if not task or task['completed'] or task['pinned']:
                raise PlanError('This change refers to missing, completed or pinned work.')
            if action == 'remove':
                working['tasks'].remove(task)
                changes.append(f'Remove {task["title"]} from {task["date"]}.')
            elif action == 'prioritise':
                task['priority'] = operation.priority
                changes.append(f'Change {task["title"]} to {operation.priority} priority.')
            else:
                day = operation.day.isoformat()
                others = [item for item in working['tasks'] if item['id'] != task['id']]
                if not can_place(working, day, task['minutes'], others, today):
                    raise PlanError('That day is outside the preparation window or over your time budget.')
                task['date'] = day
                changes.append(f'Move {task["title"]} to {day}.')
    loads = defaultdict(int)
    for task in working['tasks']:
        if task['date'] >= today.isoformat() and not task['completed']:
            loads[task['date']] += task['minutes']
    if any(value > working['candidate']['minutes_per_day'] for value in loads.values()):
        raise PlanError('Move or remove upcoming work until it fits the revised daily budget.')
    return working, changes


def local_command(state, message, bank):
    query = message.casefold()
    if query.startswith(('why', 'explain')):
        return (
            'Open “Why this task?” on an activity to see the confirmed requirement or answer excerpt behind it.',
            [],
        )
    phrases = [(s['name'].casefold(), sid) for sid, s in SKILLS.items()]
    phrases += [
        ('cv project', 'projects'),
        ('behavioural', 'star'),
        ('individual contribution', 'individual-contribution'),
    ]
    sid = next(
        (sid for phrase, sid in sorted(phrases, key=lambda item: -len(item[0])) if phrase in query), None
    )
    if sid:
        if any(term in query for term in ('less ', 'remove', 'confident', 'drop ')):
            operations = [Operation(action='remove_topic', skill_id=sid)]
            operations += [
                Operation(action='remove', task_id=task['id'])
                for task in state['tasks']
                if sid in task['skill_ids'] and not task['completed'] and not task['pinned']
            ][:3]
            return f'Review this proposal to reduce {SKILLS[sid]["name"].lower()} practice.', operations
        operations = [Operation(action='add_topic', skill_id=sid)]
        if not any(sid in task['skill_ids'] and not task['completed'] for task in state['tasks']):
            operations.append(Operation(action='add', task=suggested_task(sid, state)))
        return f'Review this proposal to prioritise {SKILLS[sid]["name"].lower()}.', operations
    return (
        'Try naming a skill, for example “Add more teamwork practice” or “I already feel confident with data structures”. You can also edit individual tasks and daily time directly.',
        [],
    )


def adaptation(state, bank, session, today=None):
    today = today or date.today()
    scores = {skill['id']: skill for skill in ranked_skills(state)}
    session_id = session['id']
    addressed = {item['skill_id'] for item in state['observations'] if item['session_id'] == session_id}
    weak = sorted(
        (
            skill
            for sid, skill in scores.items()
            if sid in addressed and skill['score'] is not None and skill['score'] < 80
        ),
        key=lambda skill: (
            skill['score'] - (8 if skill['id'] in state['candidate']['focus'] else 0),
            -skill['samples'],
        ),
    )
    for skill in weak:
        sid = skill['id']
        task = suggested_task(sid, state, skill=skill)
        pending = [
            item for item in state['tasks'] if item['date'] >= today.isoformat() and not item['completed']
        ]
        if any(t['kind'] == 'focused' and sid in t['skill_ids'] for t in pending):
            target = next(
                (
                    t
                    for t in pending
                    if t['kind'] == 'focused'
                    and sid in t['skill_ids']
                    and t['priority'] != 'high'
                    and not t['pinned']
                ),
                None,
            )
            if target:
                return (
                    f'Prioritise focused practice for {skill["name"].lower()} after your latest interview.',
                    [Operation(action='prioritise', task_id=target['id'], priority='high')],
                )
            continue
        operations = [Operation(action='add', task=task)]
        if len(schedule([task], state, state['tasks'], today)) == len(state['tasks']):
            eligible = [
                t
                for t in pending
                if not t['pinned'] and t['priority'] != 'high' and sid not in t['skill_ids']
            ]
            replacement = next(
                (
                    t
                    for t in eligible
                    if can_place(
                        state,
                        t['date'],
                        task.minutes,
                        [other for other in state['tasks'] if other['id'] != t['id']],
                        today,
                    )
                ),
                None,
            )
            if not replacement:
                continue
            operations = [
                Operation(action='remove', task_id=replacement['id']),
                Operation(action='add', task=task, day=replacement['date']),
            ]
        return (
            f'Your latest answers provide more evidence about {skill["name"].lower()}. Review a focused activity based on the updated estimate.',
            operations,
        )
    return '', []


def task_public(task, observations):
    return {
        **task,
        'resource': RESOURCES.get(task.get('resource_id')),
        'evidence': [observations[eid] for eid in task['evidence_ids'] if eid in observations],
    }


def activity_choices(bank):
    return [
        {'id': q['id'], 'title': q['title'], 'category': q['category'], 'skill_ids': q['skill_ids']}
        for q in bank.values()
    ]
