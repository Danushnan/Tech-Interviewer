from datetime import datetime, timedelta, timezone
from uuid import uuid4

from .bank import ANCHORS, DIMENSIONS
from .learning_models import DimensionScore, FollowUp, InterviewReview, QuestionReview, Selection
from .learning_plan import ranked_skills
from .learning_prompts import RUBRIC_VERSION
from .provider import structured

COUNTS = {'diagnostic': 4, 'full': 8, 'behavioural': 4, 'cv': 4, 'technical': 4, 'weak': 3, 'custom': 3}
CATEGORIES = {'behavioural': 'Behavioural', 'cv': 'CV & projects', 'technical': 'Technical'}
DURATION = {'diagnostic': 600, 'full': 1800}
FOLLOWUPS = {'diagnostic': 2, 'full': 4}
MODE_NAMES = {
    'diagnostic': 'Initial diagnostic',
    'full': 'Full tailored mock interview',
    'behavioural': 'Behavioural interview',
    'cv': 'CV and projects interview',
    'technical': 'Technical concepts interview',
    'weak': 'Priority skills interview',
    'custom': 'Focused practice',
}


def now():
    return datetime.now(timezone.utc)


def compact_profile(state):
    return {
        **{
            key: state['candidate'][key]
            for key in ('role', 'company', 'experience', 'interview_type', 'focus')
        },
        'confirmed': [
            {'index': index, 'kind': c['kind'], 'text': c['text'][:280]}
            for index, c in enumerate(state['claims'])
        ][:40],
    }


def question_options(state, bank, mode, skills, specific=None):
    if specific:
        return [bank[specific]]
    recent = {q['id'] for item in state['interviews'][:4] for q in item['questions']}
    targeted = set(skills) or (
        {s['id'] for s in ranked_skills(state)[:5]} if mode in ('weak', 'full', 'diagnostic') else set()
    )
    category = CATEGORIES.get(mode)
    questions = [
        q
        for q in bank.values()
        if (not category or category == q['category'])
        and (mode != 'custom' or targeted.intersection(q['skill_ids']))
    ]
    priority_index = {s['id']: i for i, s in enumerate(ranked_skills(state))}
    questions.sort(
        key=lambda q: (
            q['id'] in recent,
            not bool(targeted.intersection(q['skill_ids'])),
            q['difficulty'] == 'stretch' and state['candidate']['experience'] == 'Student / recent graduate',
            priority_index.get(q['skill_ids'][0], 50),
            q['difficulty'] != 'starter',
        )
    )
    if mode in ('diagnostic', 'full'):
        if mode == 'diagnostic':
            opener = bank['intro']
            questions = [opener] + [q for q in questions if q['id'] != opener['id']]
        groups = {
            c: iter([q for q in questions if q['category'] == c])
            for c in ('Behavioural', 'CV & projects', 'Technical')
        }
        balanced = []
        while len(balanced) < len(questions):
            for group in groups.values():
                item = next(group, None)
                if item:
                    balanced.append(item)
        return balanced[:30]
    return questions[:30]


async def choose_questions(state, options, mode, provider, count):
    if provider != 'ai':
        return options[
            :count
        ], 'Questions match your selected mode, preparation priorities and recent practice.'
    allowed = {q['id']: q for q in options}

    def validate(result):
        ids = [item.id for item in result.questions]
        if not set(ids) <= allowed.keys() or len(set(ids)) != len(ids) or len(ids) != count:
            raise ValueError('Selected question IDs or count are invalid')
        if mode in ('diagnostic', 'full') and len({allowed[i]['category'] for i in ids}) != 3:
            raise ValueError('Select across all three categories')
        if mode == 'diagnostic' and (
            ids[0] != 'intro' or sum(allowed[i]['category'] == 'Behavioural' for i in ids) < 2
        ):
            raise ValueError('Start with the introduction and include a second behavioural question')

    result = await structured(
        'diagnostic' if mode == 'diagnostic' else 'selection',
        Selection,
        {
            'count': count,
            'mode': mode,
            'profile': compact_profile(state),
            'self_report': state['self_report'] if mode == 'diagnostic' else None,
            'skill_priorities': [
                {k: s[k] for k in ('id', 'score', 'status', 'confidence')} for s in ranked_skills(state)[:15]
            ],
            'recent_ids': [q['id'] for item in state['interviews'][:4] for q in item['questions']],
            'allowed_questions': [
                {k: q[k] for k in ('id', 'title', 'category', 'skill_ids', 'difficulty')} for q in options
            ],
        },
        validate,
        state=state,
    )
    return [
        {**allowed[item.id], 'title': item.wording or allowed[item.id]['title']} for item in result.questions
    ], result.rationale


def new_session(start, questions, rationale, source):
    timestamp = now()
    duration = DURATION.get(start.mode, 900)
    return {
        'id': uuid4().hex,
        'mode': start.mode,
        'title': MODE_NAMES[start.mode],
        'input_mode': start.input_mode,
        'source': source,
        'task_id': start.task_id,
        'started_at': timestamp.isoformat(),
        'expires_at': (timestamp + timedelta(seconds=duration)).isoformat(),
        'finished_at': None,
        'duration_seconds': None,
        'status': 'active',
        'questions': questions,
        'rationale': rationale,
        'position': 0,
        'followups': 0,
        'turns': [],
        'report': None,
        'prompt': {'id': uuid4().hex, 'question': questions[0]['title'], 'followup': False},
    }


def expired(session):
    return now() >= datetime.fromisoformat(session['expires_at'])


def public_session(session):
    visible = {key: value for key, value in session.items() if key != 'questions'}
    visible['total_questions'] = len(session['questions'])
    visible['questions_answered'] = len({t['question_id'] for t in session['turns'] if t['answer']})
    return visible


async def follow_up(session, answer, state):
    if not answer or session['prompt']['followup'] or expired(session):
        return None
    if session['followups'] >= FOLLOWUPS.get(session['mode'], 2):
        return None
    question = session['questions'][session['position']]
    if session['source'] in ('demo', 'private'):
        return question['follow_up'] if len(answer.split()) < 20 and session['position'] % 2 == 0 else None
    result = await structured(
        'followup',
        FollowUp,
        {
            'profile': compact_profile(state),
            'question': question['title'],
            'answer': answer,
            'recent_turns': [
                {'question': t['question'], 'answer': (t['answer'] or '')[:900]}
                for t in session['turns'][-2:]
            ],
            'competency': question['expected'],
            'primary_remaining': len(session['questions']) - session['position'] - 1,
        },
        state=state,
    )
    return result.question


def save_turn(session, request, followup):
    prompt = session['prompt']
    question_id = session['questions'][session['position']]['id']
    session['turns'].append(
        {
            'id': prompt['id'],
            'question_id': question_id,
            'question': prompt['question'],
            'followup': prompt['followup'],
            'answer': request.answer,
            'speech': request.speech.model_dump() if request.answer and request.speech else None,
            'created_at': now().isoformat(),
        }
    )
    if followup and not expired(session):
        session['followups'] += 1
        session['prompt'] = {'id': uuid4().hex, 'question': followup, 'followup': True}
        return
    session['position'] += 1
    if session['position'] >= len(session['questions']) or expired(session):
        stop(session)
    else:
        session['prompt'] = {
            'id': uuid4().hex,
            'question': session['questions'][session['position']]['title'],
            'followup': False,
        }


def stop(session):
    if session['status'] == 'active':
        ended = min(now(), datetime.fromisoformat(session['expires_at']))
        session['status'] = 'ready'
        session['finished_at'] = ended.isoformat()
        session['duration_seconds'] = round(
            (ended - datetime.fromisoformat(session['started_at'])).total_seconds()
        )
        session['prompt'] = None


def answered_questions(session):
    return {
        q['id']: (q, [t for t in session['turns'] if t['question_id'] == q['id'] and t['answer']])
        for q in session['questions']
        if any(t['question_id'] == q['id'] and t['answer'] for t in session['turns'])
    }


def validate_review(review, answered):
    ids = [item.question_id for item in review.reviews]
    if len(ids) != len(set(ids)) or set(ids) != set(answered):
        raise ValueError('Feedback did not match the answered questions')
    for item in review.reviews:
        question, turns = answered[item.question_id]
        dimensions = set()
        for dimension in item.dimensions:
            ids_for_dimension = question['rubric'].get(dimension.dimension)
            if (
                ids_for_dimension is None
                or dimension.dimension in dimensions
                or not set(dimension.skill_ids) <= set(ids_for_dimension)
            ):
                raise ValueError('Feedback contains an invalid rubric dimension or skill')
            if len(dimension.skill_ids) != len(set(dimension.skill_ids)):
                raise ValueError('Feedback repeats a skill in a rubric dimension')
            if len(dimension.evidence.strip()) < 4 or not any(
                dimension.evidence in t['answer'] for t in turns
            ):
                raise ValueError('Feedback evidence was not found in the answer')
            dimensions.add(dimension.dimension)
        if item.strength and not item.dimensions:
            raise ValueError('A verified strength needs evidence')


def local_review(answered, demo):
    reviews = []
    for question, turns in answered.values():
        answer = turns[0]['answer']
        words = answer.split()
        dimensions = []
        if demo and len(words) >= 4:
            evidence = answer[:160].strip()
            for dimension, skills in question['rubric'].items():
                if dimension in {'correctness', 'consistency'}:
                    continue
                signals = {
                    'contribution': ('i built', 'i wrote', 'i implemented', 'i designed'),
                    'outcome': ('result', 'learned', 'therefore'),
                    'reasoning': ('because', 'so that', 'trade-off'),
                    'tradeoffs': ('instead', 'trade-off', 'alternative'),
                    'evidence': ('for example', 'tested', 'measured'),
                }.get(dimension, ('first', 'then', 'because'))
                score = (2 if len(words) < 20 else 3) + int(any(s in answer.casefold() for s in signals))
                dimensions.append(
                    DimensionScore(
                        dimension=dimension,
                        score=score,
                        evidence=evidence,
                        skill_ids=skills,
                        rationale='Synthetic study scoring uses visible writing cues to illustrate this rubric.',
                        improvement=question['expected'],
                    )
                )
        reviews.append(
            QuestionReview(
                question_id=question['id'],
                dimensions=dimensions,
                strength='You included a concrete action to build on.'
                if dimensions
                and any(
                    signal in answer.casefold()
                    for signal in ('i built', 'i wrote', 'i implemented', 'i designed', 'i tested')
                )
                else None,
                improvement=question['expected'],
                next_step='Try the same question again and add one specific detail that you can verify.',
                outline=[
                    'Open with the context.',
                    'Explain the key decision or action.',
                    'Describe what changed or what you learned.',
                ],
            )
        )
    summary = (
        'Synthetic demo feedback illustrates evidence, estimates and plan adaptation. '
        'The example scores use simple writing cues.'
        if demo
        else 'Private practice checklist. Compare each response with the question guide and choose one concrete improvement.'
    )
    return InterviewReview(summary=summary, reviews=reviews)


async def review_interview(state, session):
    answered = answered_questions(session)
    source = session['source']
    if not answered or source != 'ai':
        return local_review(answered, source == 'demo')
    return await structured(
        'evaluate',
        InterviewReview,
        {
            'profile': compact_profile(state),
            'rubric_version': RUBRIC_VERSION,
            'anchors': ANCHORS,
            'questions': [
                {
                    'id': q['id'],
                    'question': q['title'],
                    'expected': q['expected'],
                    'rubric': {
                        key: {'description': DIMENSIONS[key], 'allowed_skills': values}
                        for key, values in q['rubric'].items()
                    },
                    'turns': [{'question': t['question'], 'answer': t['answer']} for t in turns],
                }
                for q, turns in answered.values()
            ],
        },
        lambda result: validate_review(result, answered),
        state=state,
    )


def build_report(session, review, threshold):
    averaged = [
        sum(dim.score for dim in item.dimensions) / len(item.dimensions)
        for item in review.reviews
        if item.dimensions
    ]
    score = round(sum(averaged) / len(averaged) * 20) if averaged else None
    sufficient = session['mode'] == 'full' and len(averaged) >= 6
    result = ('Pass' if score >= threshold else 'Fail') if sufficient else 'Insufficient evidence'
    observations = []
    for item in review.reviews:
        for dim in item.dimensions:
            for skill in dim.skill_ids:
                observations.append(
                    {
                        'id': uuid4().hex,
                        'session_id': session['id'],
                        'question_id': item.question_id,
                        'skill_id': skill,
                        'dimension': dim.dimension,
                        'score': dim.score * 20,
                        'excerpt': dim.evidence,
                        'rationale': dim.rationale,
                        'improvement': dim.improvement,
                        'created_at': session['finished_at'],
                        'source': session['source'],
                    }
                )
    return {
        'summary': review.summary,
        'reviews': [item.model_dump() for item in review.reviews],
        'score': score,
        'benchmark': result,
        'threshold': threshold,
        'rubric_version': RUBRIC_VERSION,
        'scored_questions': len(averaged),
        'skill_ids': sorted({item['skill_id'] for item in observations}),
        'evidence_level': 'Multiple answers'
        if len(averaged) >= 4
        else 'Limited evidence'
        if averaged
        else 'Unassessed',
    }, observations
