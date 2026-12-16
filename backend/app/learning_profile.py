import re
from datetime import date, timedelta
from uuid import uuid4

from .learning_models import Candidate, Claim, Documents, ProfileExtraction, ProfileExtractionDraft, TargetHint
from .provider import SourceEvidenceError, structured

SELF_QUESTIONS = [
    'What do you find most challenging about interviews?',
    'Which questions do you feel least confident answering?',
    'What experience do you already have with interviews or mock interviews?',
    'Which technical or behavioural topics would you most like help with?',
    'What would you like to be able to do by interview day?',
]
SYNTHETIC_CV = """Maya Patel · Final-year Computer Science student
Education: BSc Computer Science, Northbridge University (fictional)
Skills: Python, React, TypeScript, SQL, Git
Project: Campus Rooms, a booking tool for student study spaces
Experience: Implemented the booking API and wrote tests for overlapping reservations.
Project: Community Pantry, a team inventory dashboard built with React and SQLite
Achievement: Presented the working Campus Rooms prototype at a fictional student showcase."""
SYNTHETIC_JOB = """Graduate Software Engineer · Willow Systems (fictional)
Requirement: Explain technical decisions clearly to teammates.
Requirement: Write automated tests for APIs and reason about SQL data integrity.
Responsibility: Collaborate with a small delivery team to implement and review changes."""
SYNTHETIC_MANUAL = 'I need more practice explaining my personal contribution to Campus Rooms and structuring behavioural answers.'


def initial_state(legacy):
    demo = legacy.get('synthetic_workspace', False)
    old = legacy.get('profile', {}) if legacy.get('onboarded') and not demo else {}
    candidate = Candidate(
        name=old.get('name') or ('Maya Patel' if demo else 'Student'),
        role=old.get('role') or 'Graduate Software Engineer',
        company=old.get('company') or ('Willow Systems' if demo else ''),
        interview_date=old.get('interview_date') or (date.today() + timedelta(days=7) if demo else None),
        experience=old.get('experience') or 'Student / recent graduate',
        minutes_per_day=old.get('minutes_per_day', 30),
        focus=['individual-contribution', 'star'] if demo else [],
        consent_ai=old.get('consent_ai', False),
    ).model_dump(mode='json')
    documents = Documents(
        cv={'filename': 'maya-patel-synthetic-cv.txt', 'text': SYNTHETIC_CV}
        if demo
        else {'text': old['cv']}
        if old.get('cv')
        else None,
        job_description={'filename': 'willow-systems-synthetic-job.txt', 'text': SYNTHETIC_JOB}
        if demo
        else {'text': old['job_description']}
        if old.get('job_description')
        else None,
        manual=SYNTHETIC_MANUAL if demo else '',
    ).model_dump()
    return {
        'identity': uuid4().hex,
        'synthetic': demo,
        'candidate': candidate,
        'documents': documents,
        'claims': [],
        'confirmed': False,
        'plan_start': None,
        'self_report': None,
        'interviews': [],
        'observations': [],
        'corrections': [],
        'tasks': [],
        'excluded_topics': [],
        'proposals': [],
        'revisions': [],
        'activities': {},
        'plan_version': 0,
        'profile_version': 0,
        'version': 0,
        'generated': False,
    }


def source_text(documents, source):
    if source == 'user':
        return documents.manual
    document = getattr(documents, source)
    return document.text if document else ''


def verify_claims(claims, documents, confirm=False):
    for index, claim in enumerate(claims):
        if confirm and claim.source == 'user':
            continue
        if not claim.excerpt or claim.excerpt not in source_text(documents, claim.source):
            raise SourceEvidenceError(f'claims[{index}].excerpt')


def clean_documents(documents):
    for source in ('cv', 'job_description', 'cover_letter'):
        doc = getattr(documents, source)
        if doc:
            doc.text = '\n'.join(' '.join(line.split()) for line in doc.text.splitlines() if line.strip())
    documents.manual = documents.manual.strip()


def verify_extraction(result, documents):
    verify_claims(result.claims, documents)
    job = source_text(documents, 'job_description')
    for field in ('target_role', 'target_company'):
        hint = getattr(result, field)
        if hint and (hint.excerpt not in job or hint.text.casefold() not in hint.excerpt.casefold()):
            raise SourceEvidenceError(field)


async def extract_profile(candidate, documents, provider, *, state=None):
    clean_documents(documents)
    if not any(
        source_text(documents, source) for source in ('cv', 'job_description', 'cover_letter', 'user')
    ):
        return ProfileExtraction(claims=[], inferences=[])
    if provider == 'ai':
        return await structured(
            'profile',
            ProfileExtractionDraft,
            {
                'role': candidate.role,
                'experience': candidate.experience,
                'documents': documents.model_dump(),
            },
            lambda result: verify_extraction(result, documents),
            state=state,
        )
    claims = []
    label_kinds = {
        'education': 'education',
        'skills': 'technical_skill',
        'project': 'project',
        'role': 'role',
        'experience': 'experience',
        'achievement': 'achievement',
        'requirement': 'requirement',
        'responsibility': 'responsibility',
        'topic': 'preparation_topic',
    }
    for source in ('cv', 'job_description', 'cover_letter', 'user'):
        for line in source_text(documents, source).splitlines():
            line = re.sub(r'^\s*[-•]\s*', '', line).strip()
            label, sep, value = line.partition(':')
            kind = label_kinds.get(label.casefold())
            if kind and sep and value.strip():
                claims.append(Claim(kind=kind, text=value.strip()[:600], source=source, excerpt=line[:600]))
            elif line and source in ('user', 'job_description') and '@' not in line and ' · ' not in line:
                kind = 'requirement' if source == 'job_description' else 'experience'
                claims.append(Claim(kind=kind, text=line[:600], source=source, excerpt=line[:600]))
    inferences = (
        ['Check whether focused project and STAR practice would fit your interview goal.']
        if provider == 'demo'
        else []
    )
    targets = {}
    for line in source_text(documents, 'job_description').splitlines()[:3]:
        label, separator, value = line.partition(':')
        if (
            separator
            and label.casefold() in {'role', 'company'}
            and 0 < len(value.strip()) <= 120
            and len(line) <= 220
        ):
            targets[f'target_{label.casefold()}'] = TargetHint(text=value.strip(), excerpt=line)
        elif ' · ' in line and len(line) <= 220:
            role, company = line.split(' · ', maxsplit=1)
            company = company.removesuffix(' (fictional)')
            if role.strip() and company.strip():
                targets.setdefault('target_role', TargetHint(text=role, excerpt=line))
                targets.setdefault('target_company', TargetHint(text=company, excerpt=line))
    return ProfileExtraction(claims=claims[:40], inferences=inferences, **targets)
