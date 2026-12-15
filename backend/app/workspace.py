import re
import secrets

from fastapi import Cookie, Header, Response

from . import db
from .planner import new_workspace


def workspace(
    response: Response,
    prepwise_workspace: str | None = Cookie(default=None),
    prepwise_demo: str | None = Cookie(default=None),
    x_prepwise_demo: str | None = Header(default=None),
):
    demo = x_prepwise_demo == '1'
    key = prepwise_demo if demo else prepwise_workspace
    data = db.read_workspace(key) if key and re.fullmatch(r'[A-Za-z0-9_-]{40,64}', key) else None
    if data is None or bool(data.get('synthetic_workspace')) != demo:
        key = secrets.token_urlsafe(32)
        data = new_workspace()
        data['synthetic_workspace'] = demo
        db.create_workspace(key, data)
        response.set_cookie(
            'prepwise_demo' if demo else 'prepwise_workspace',
            key,
            httponly=True,
            samesite='strict',
            max_age=60 * 60 * 24 * 30,
        )
    return key, data
