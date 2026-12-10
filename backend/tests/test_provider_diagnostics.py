import asyncio
import copy
import json
from types import SimpleNamespace

import httpx
import pytest

from backend.app import learning_api, provider
from backend.app.learning_models import (
    ActivityFeedback, Candidate, Documents, ExtractionRequest, FollowUp, InterviewReview, PlanResponse,
    ProfileExtraction, Selection, TaskRecommendations,
)
from backend.app.learning_profile import extract_profile
from backend.app.learning_profile import initial_state
from backend.app.learning_plan import validate_recommendations
from backend.app.bank import QUESTIONS


@pytest.mark.parametrize(
    ('content', 'finish_reason', 'expected', 'log_message'),
    [
        ('{"claims": [], "inferences": []}', 'length', 'token limit', 'token limit'),
        ('{"claims": "PRIVATE DOCUMENT", "inferences": []}', 'stop', 'JSON format', 'list_type'),
        ('{"claims": [], "inferences": []}', 'stop', 'source text', 'source evidence'),
    ],
)
def test_provider_failure_diagnostics(monkeypatch, caplog, content, finish_reason, expected, log_message):
    settings = SimpleNamespace(
        llm_provider='openrouter', llm_model='test', llm_api_key='PRIVATE KEY',
        llm_timeout_seconds=10, llm_attempts=1,
    )
    monkeypatch.setattr(provider, 'get_settings', lambda: settings)

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, **kwargs):
            assert kwargs['json']['max_tokens'] == 8000
            return httpx.Response(200, request=httpx.Request('POST', url), json={
                'choices': [{'finish_reason': finish_reason, 'message': {'content': content}}],
            })

    monkeypatch.setattr(provider.httpx, 'AsyncClient', lambda **kwargs: Client())

    def reject_evidence(result):
        raise ValueError('PRIVATE DOCUMENT')

    with pytest.raises(provider.ProviderError, match=expected):
        asyncio.run(provider.structured('profile', ProfileExtraction, {}, reject_evidence))
    assert log_message in caplog.text
    assert 'PRIVATE DOCUMENT' not in caplog.text
    assert 'PRIVATE KEY' not in caplog.text


def test_provider_accepts_completed_valid_response(monkeypatch):
    settings = SimpleNamespace(
        llm_provider='openrouter', llm_model='test', llm_api_key='test',
        llm_timeout_seconds=10, llm_attempts=1,
    )
    monkeypatch.setattr(provider, 'get_settings', lambda: settings)

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, **kwargs):
            return httpx.Response(200, request=httpx.Request('POST', url), json={
                'choices': [{'finish_reason': 'stop', 'message': {
                    'content': json.dumps({'claims': [], 'inferences': []}),
                }}],
            })

    monkeypatch.setattr(provider.httpx, 'AsyncClient', lambda **kwargs: Client())
    result = asyncio.run(provider.structured('profile', ProfileExtraction, {}))
    assert result.claims == []


def test_diagnostic_retries_with_character_limit_feedback(monkeypatch, caplog):
    settings = SimpleNamespace(
        llm_provider='openrouter', llm_model='openrouter/free', llm_api_key='PRIVATE KEY',
        llm_timeout_seconds=10, llm_attempts=2,
    )
    monkeypatch.setattr(provider, 'get_settings', lambda: settings)
    records = []

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, **kwargs):
            records.append(copy.deepcopy(kwargs['json']))
            content = json.dumps({
                'questions': [{'id': 'intro'}],
                'rationale': 'PRIVATE DOCUMENT ' * 20 if len(records) == 1 else 'A short rationale.',
            })
            return httpx.Response(200, request=httpx.Request('POST', url), json={
                'choices': [{'finish_reason': 'stop', 'message': {'content': content}}],
            })

    monkeypatch.setattr(provider.httpx, 'AsyncClient', lambda **kwargs: Client())
    result = asyncio.run(provider.structured('diagnostic', Selection, {'count': 1}))
    assert result.rationale == 'A short rationale.'
    assert len(records) == 2
    assert records[0]['response_format']['type'] == 'json_schema'
    definition = records[0]['response_format']['json_schema']
    assert definition['strict'] is True
    assert definition['schema']['properties']['rationale']['maxLength'] == 220
    question_schema = definition['schema']['$defs']['SelectionItem']
    assert 'wording' in question_schema['required']
    assert 'default' not in question_schema['properties']['wording']
    assert records[0]['provider']['require_parameters'] is True
    feedback = records[1]['messages'][2]['content']
    assert 'rationale' in feedback and '220' in feedback and 'characters' in feedback
    assert records[0]['messages'][1] == records[1]['messages'][1]
    assert 'PRIVATE DOCUMENT' not in feedback + caplog.text


@pytest.mark.parametrize('provider_name', ['openrouter', 'openai'])
def test_feedback_reserves_output_budget_and_recovers_from_reasoning_cutoff(monkeypatch, provider_name):
    settings = SimpleNamespace(
        llm_provider=provider_name, llm_model='test', llm_api_key='test',
        llm_timeout_seconds=10, llm_attempts=2,
    )
    monkeypatch.setattr(provider, 'get_settings', lambda: settings)
    records = []

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, **kwargs):
            records.append(copy.deepcopy(kwargs['json']))
            if len(records) == 1:
                body = {
                    'choices': [{'finish_reason': 'length', 'message': {'content': ''}}],
                    'usage': {'completion_tokens': 6500,
                              'completion_tokens_details': {'reasoning_tokens': 6500}},
                }
            else:
                body = {'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps({
                    'summary': 'Clarify your personal contribution.',
                    'reviews': [{'question_id': 'intro', 'dimensions': [],
                                 'improvement': 'Describe what you did.', 'next_step': 'Practise an example.'}],
                })}}]}
            return httpx.Response(200, request=httpx.Request('POST', url), json=body)

    monkeypatch.setattr(provider.httpx, 'AsyncClient', lambda **kwargs: Client())
    result = asyncio.run(provider.structured('evaluate', InterviewReview, {}))
    assert len(result.reviews) == 1
    assert 'used all output tokens for reasoning' in records[1]['messages'][2]['content']
    if provider_name == 'openrouter':
        assert records[0]['reasoning'] == {'max_tokens': 1024}
        assert records[1]['reasoning'] == {'enabled': False}
        assert records[0]['max_tokens'] == 10000
        assert records[0]['response_format']['type'] == 'json_schema'
        assert records[0]['provider']['require_parameters'] is True
    else:
        assert 'reasoning' not in records[0]
        assert records[0]['max_completion_tokens'] == 6500


def test_profile_retries_invalid_excerpt_with_specific_feedback(monkeypatch, caplog):
    settings = SimpleNamespace(
        llm_provider='openrouter', llm_model='openrouter/free', llm_api_key='PRIVATE KEY',
        llm_timeout_seconds=10, llm_attempts=2,
    )
    monkeypatch.setattr(provider, 'get_settings', lambda: settings)
    records = []

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, **kwargs):
            records.append(copy.deepcopy(kwargs['json']))
            content = json.dumps({
                'claims': [{
                    'kind': 'technical_skill', 'text': 'Python', 'source': 'cv',
                    'excerpt': 'PRIVATE INVENTED EXCERPT' if len(records) == 1 else 'Skills: Python',
                }],
                'inferences': [],
            })
            return httpx.Response(200, request=httpx.Request('POST', url), json={
                'choices': [{'finish_reason': 'stop', 'message': {'content': content}}],
            })

    monkeypatch.setattr(provider.httpx, 'AsyncClient', lambda **kwargs: Client())
    result = asyncio.run(extract_profile(
        Candidate(name='Fictional Student', role='Software Engineer'),
        Documents(cv={'text': 'Skills: Python'}), 'ai',
    ))
    assert result.claims[0].excerpt == 'Skills: Python'
    definition = records[0]['response_format']['json_schema']['schema']
    assert definition['properties']['claims']['maxItems'] == 16
    claim_schema = definition['$defs']['CompactClaim']
    assert claim_schema['properties']['text']['maxLength'] == 220
    assert claim_schema['properties']['excerpt']['maxLength'] == 220
    feedback = records[1]['messages'][2]['content']
    assert 'claims[0].excerpt' in feedback + caplog.text
    assert 'Never paraphrase' in feedback
    assert 'PRIVATE INVENTED EXCERPT' not in feedback + caplog.text
    assert records[0]['messages'][1] == records[1]['messages'][1]


WORKFLOW_OUTPUTS = {
    'profile': (ProfileExtraction, {'claims': [], 'inferences': []}),
    'diagnostic': (Selection, {'questions': [{'id': 'intro'}], 'rationale': 'A concise selection.'}),
    'selection': (Selection, {'questions': [{'id': 'intro'}], 'rationale': 'A concise selection.'}),
    'followup': (FollowUp, {'question': None}),
    'evaluate': (InterviewReview, {'summary': 'Practise explaining your contribution.', 'reviews': []}),
    'tasks': (TaskRecommendations, {'tasks': [{
        'title': 'Draft a STAR story', 'description': 'Describe one real teamwork example.',
        'skill_ids': ['star'], 'kind': 'star', 'minutes': 15, 'priority': 'high',
        'criteria': 'Write situation, task, action and result.', 'reasons': ['Practise structure.'],
    }]}),
    'assistant': (PlanResponse, {'message': 'Your plan prioritises practice.', 'operations': []}),
    'activity': (ActivityFeedback, {'suggestions': ['Explain what you personally did.']}),
}


@pytest.mark.parametrize('workflow', WORKFLOW_OUTPUTS)
def test_all_workflows_bound_reasoning_and_recover_after_cutoff(monkeypatch, workflow):
    assert set(WORKFLOW_OUTPUTS) == set(provider.INSTRUCTIONS)
    schema, output = WORKFLOW_OUTPUTS[workflow]
    settings = SimpleNamespace(
        llm_provider='openrouter', llm_model='openrouter/free', llm_api_key='test',
        llm_timeout_seconds=10, llm_attempts=2,
    )
    monkeypatch.setattr(provider, 'get_settings', lambda: settings)
    records = []

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, **kwargs):
            records.append(copy.deepcopy(kwargs['json']))
            if len(records) == 1:
                body = {
                    'choices': [{'finish_reason': 'length', 'message': {'content': ''}}],
                    'usage': {'completion_tokens': 4200,
                              'completion_tokens_details': {'reasoning_tokens': 4201}},
                }
            else:
                body = {'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps(output)}}]}
            return httpx.Response(200, request=httpx.Request('POST', url), json=body)

    monkeypatch.setattr(provider.httpx, 'AsyncClient', lambda **kwargs: Client())
    result = asyncio.run(provider.structured(workflow, schema, {}))
    assert isinstance(result, schema)
    assert len(records) == 2
    for record in records:
        assert record['response_format']['type'] == 'json_schema'
        assert record['provider']['require_parameters'] is True
        assert record['max_tokens'] > 1024 + 2000
    assert records[0]['reasoning'] == {'max_tokens': 1024}
    assert records[1]['reasoning'] == {'enabled': False}
    if workflow == 'tasks':
        assert records[0]['max_tokens'] == 10000
    assert 'used all output tokens for reasoning' in records[1]['messages'][2]['content']


@pytest.mark.parametrize('failure', ['reasoning_cutoff', 'unsupported_reasoning', 'invalid_excerpt'])
def test_profile_uses_local_extraction_if_provider_fails(monkeypatch, failure):
    settings = SimpleNamespace(
        llm_provider='openrouter', llm_model='openrouter/free', llm_api_key='test',
        llm_timeout_seconds=10, llm_attempts=2,
    )
    monkeypatch.setattr(provider, 'get_settings', lambda: settings)
    records = []

    def respond(request):
        records.append(json.loads(request.content))
        if len(records) == 2 and failure == 'unsupported_reasoning':
            return httpx.Response(400)
        if failure == 'invalid_excerpt':
            return httpx.Response(200, json={'choices': [{
                'finish_reason': 'stop',
                'message': {'content': json.dumps({'claims': [{
                    'kind': 'technical_skill', 'text': 'SQL', 'source': 'cv', 'excerpt': 'Skills: SQL',
                }], 'inferences': []})},
            }]})
        return httpx.Response(200, json={
            'model': 'liquid/lfm-3-1.7b:free',
            'choices': [{'finish_reason': 'length', 'message': {'content': None}}],
            'usage': {'completion_tokens': 8000, 'completion_tokens_details': {'reasoning_tokens': 8000}},
        })

    client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(provider.httpx, 'AsyncClient', lambda **kwargs: client)
    request = ExtractionRequest(
        candidate=Candidate(name='Fictional Student', role='Software Engineer', consent_ai=True),
        documents=Documents(cv={'text': 'Skills: Python'}),
    )
    result = asyncio.run(learning_api.extract(request, context=('workspace', {'synthetic': False})))

    assert len(records) == 2
    if failure != 'invalid_excerpt':
        assert records[1]['reasoning'] == {'enabled': False}
    assert result['source'] == 'private'
    assert result['claims'][0]['excerpt'] == 'Skills: Python'
    assert result['documents']['cv']['text'] == 'Skills: Python'
    assert request.candidate.consent_ai is True


def test_plan_retry_receives_failed_business_rule(monkeypatch):
    settings = SimpleNamespace(
        llm_provider='openrouter', llm_model='openrouter/free', llm_api_key='test',
        llm_timeout_seconds=10, llm_attempts=2,
    )
    monkeypatch.setattr(provider, 'get_settings', lambda: settings)
    records = []
    state = initial_state({})

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, **kwargs):
            records.append(copy.deepcopy(kwargs['json']))
            output = copy.deepcopy(WORKFLOW_OUTPUTS['tasks'][1])
            if len(records) == 1:
                # A technical concept task requires a linked practice question.
                output['tasks'][0]['kind'] = 'concept'
                output['tasks'].append(copy.deepcopy(WORKFLOW_OUTPUTS['tasks'][1]['tasks'][0]))
                output['tasks'][1]['requirement_indices'] = [39]
            return httpx.Response(200, request=httpx.Request('POST', url), json={
                'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps(output)}}],
            })

    monkeypatch.setattr(provider.httpx, 'AsyncClient', lambda **kwargs: Client())

    def validate(result):
        validate_recommendations(result, state, QUESTIONS)

    result = asyncio.run(provider.structured('tasks', TaskRecommendations, {}, validate))
    assert result.tasks[0].kind == 'star'
    assert len(records) == 2
    assert 'This activity needs a practice question.' in records[1]['messages'][2]['content']
    assert 'tasks[0]' in records[1]['messages'][2]['content']
    assert 'tasks[1]' in records[1]['messages'][2]['content']
    assert 'unknown job requirement' in records[1]['messages'][2]['content']
    rejected = json.loads(records[1]['messages'][3]['content'])['rejected_response']
    assert rejected['tasks'][0]['kind'] == 'concept'
    assert records[1]['messages'][3]['role'] == 'user'
    assert 'untrusted data' in records[1]['messages'][2]['content']
