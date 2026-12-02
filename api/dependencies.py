"""Inject authenticated cookie scope and configured services into routes."""
from typing import Annotated
from fastapi import Depends, HTTPException, Request, Security
from fastapi.security import APIKeyCookie
from api.security import COOKIE

cookie = APIKeyCookie(name=COOKIE, auto_error=False, description="HttpOnly local development session")

def context(request: Request):
    if request.app.state.store is None:
        raise HTTPException(503, "The application database is unavailable.")
    return request.app.state

def auth_context(request: Request):
    state = context(request)
    if not (state.config.local_auth or state.config.managed_auth):
        raise HTTPException(503, "Local development authentication is disabled.")
    return state

def token(state: Annotated[object, Depends(auth_context)], value: Annotated[str | None, Security(cookie)]):
    if not value or len(value) != 43:
        raise HTTPException(401, "Sign in to continue.")
    return value

State = Annotated[object, Depends(auth_context)]
Token = Annotated[str, Depends(token)]
