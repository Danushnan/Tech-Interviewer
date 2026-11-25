import json

import httpx
from pydantic import ValidationError

from .config import get_settings
from .learning_prompts import BASE, INSTRUCTIONS, PROMPT_VERSION


class ProviderError(RuntimeError):
    pass


def read_context(candidate, demo):
    if demo:
        return 'demo'
    if not candidate.get('consent_ai'):
        return 'private'
    settings = get_settings()
    if settings.llm_provider == 'demo' or not settings.llm_api_key or not settings.llm_model:
        raise ProviderError(
            'AI is unavailable. Configure the provider, turn off external text sharing for private practice, or open the synthetic demo.'
        )
    return 'ai'


async def structured(workflow, schema, context, validate=None):
    settings = get_settings()
    base = (
        'https://api.openai.com/v1' if settings.llm_provider == 'openai' else 'https://openrouter.ai/api/v1'
    )
    payload = {
        'model': settings.llm_model,
        'messages': [
            {
                'role': 'system',
                'content': f'{BASE}\nVersion: {PROMPT_VERSION}\n{INSTRUCTIONS[workflow]}\n'
                f'Schema: {json.dumps(schema.model_json_schema(), ensure_ascii=False)}',
            },
            {'role': 'user', 'content': json.dumps(context, ensure_ascii=False)},
        ],
        'response_format': {'type': 'json_object'},
    }
    token_limit = 'max_completion_tokens' if settings.llm_provider == 'openai' else 'max_tokens'
    payload[token_limit] = {'evaluate': 6500, 'tasks': 4200, 'profile': 4000}.get(workflow, 2400)
    async with httpx.AsyncClient(timeout=httpx.Timeout(settings.llm_timeout_seconds, connect=8)) as client:
        for _ in range(settings.llm_attempts):
            try:
                response = await client.post(
                    f'{base}/chat/completions',
                    json=payload,
                    headers={'Authorization': f'Bearer {settings.llm_api_key}'},
                )
                response.raise_for_status()
                content = response.json()['choices'][0]['message']['content']
                result = schema.model_validate_json(content)
                if validate:
                    validate(result)
                return result
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code not in (408, 429) and exc.response.status_code < 500:
                    break
            except (httpx.RequestError, ValidationError, ValueError, KeyError, IndexError, TypeError):
                continue
    raise ProviderError(
        'The AI provider could not return a valid response. Your saved work is available. Check the provider configuration or try again.'
    )
