import base64
import hashlib
import hmac
from typing import Annotated, Literal

from cryptography.fernet import Fernet, InvalidToken
from pydantic import BaseModel, Field, StringConstraints


class LLMKeyUpdate(BaseModel):
    provider: Literal['openai', 'anthropic']
    api_key: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r'^[!-~]{1,512}$')] = Field(repr=False)


def credential_cipher(settings):
    secret = settings.llm_credentials_secret or settings.llm_api_key
    if not secret:
        return None
    purpose = b'prepwise/workspace-llm-credentials/v1'
    return Fernet(base64.urlsafe_b64encode(hmac.digest(secret.encode(), purpose, hashlib.sha256)))


def open_workspace_key(state, settings):
    if not state or state.get('synthetic') or not (saved := state.get('llm_key')):
        return None
    cipher = credential_cipher(settings)
    if cipher is None:
        return None
    try:
        key = cipher.decrypt(saved['token'].encode()).decode()
    except InvalidToken:
        return None
    return saved['provider'], key
