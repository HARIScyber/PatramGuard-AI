"""HTTPS, single-operator web workspace for container hosts."""

import hashlib
import secrets
import time
from urllib.parse import parse_qs

from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from backend.config import PROJECT_ROOT, get_settings
from backend.main import create_app
from backend.security.access_control import (
    Principal, get_admin_principal, get_current_principal, get_reviewer_principal,
)
from backend.security.resource_controls import enforce_rate_limit

COOKIE = "__Host-patramguard"
MAX_SESSIONS = 8


def login_page(message="", status_code=200):
    return HTMLResponse(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sign in · PatramGuard AI</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;display:grid;place-items:center;min-height:100vh;padding:24px;
font:16px/1.5 system-ui,sans-serif;background:#f1f5fc;color:#142340}}
main{{width:min(100%,416px);padding:32px;background:white;border:1px solid #dce4ef;border-radius:18px;
box-shadow:0 12px 40px #1423400c}}strong{{color:#3152ba}}h1{{font-size:26px;margin:22px 0 4px}}
p{{color:#53617a;font-size:14px;margin:0 0 22px}}label{{font-size:14px;font-weight:600}}
input,button{{display:block;width:100%;padding:12px;font:inherit;border:1px solid #a3b2c9;
border-radius:8px;margin:6px 0 16px}}button{{border:0;background:#254fba;color:white;cursor:pointer;
font-weight:600;margin-bottom:0}}[role=alert]{{color:#a32222}}[role=alert]:empty{{display:none}}
</style></head><body><main><strong>PatramGuard AI</strong><h1>Sign in to your workspace</h1>
<p>Use the workspace password from your administrator. No username or API key is needed.</p>
<form action="/workspace/login" method="post">
<label for="password">Workspace password</label>
<input id="password" name="password" type="password" autocomplete="current-password" required maxlength="256">
<p role="alert">{message}</p><button type="submit">Sign in</button></form></main></body></html>""",
                        status_code=status_code)


def operator_dependency(role):
    def authenticated_operator():
        return Principal(subject="workspace-operator", role=role, auth_type="workspace")
    return authenticated_operator


def session_digest(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def create_hosted_app():
    settings = get_settings()
    if settings.app_env != "production" or len(settings.admin_api_key) < 32:
        raise RuntimeError("Set APP_ENV=production and a random ADMIN_API_KEY of at least 32 characters.")
    password = settings.workspace_password
    if not 32 <= len(password.strip()) <= 256 or password != password.strip() or password in (
        settings.admin_api_key, settings.api_key, settings.reviewer_api_key, settings.auth_bootstrap_admin_key,
        settings.patram_api_key, settings.hf_token,
    ):
        raise RuntimeError("Set WORKSPACE_PASSWORD to a distinct random secret of 32–256 characters.")
    sessions: dict[bytes, float] = {}
    app = create_app(credential_management=False)

    # All workspace routes share one operator identity after the outer login.
    for dependency, role in (
        (get_current_principal, "user"),
        (get_reviewer_principal, "reviewer"),
        (get_admin_principal, "administrator"),
    ):
        app.dependency_overrides[dependency] = operator_dependency(role)

    async def sign_in(request):
        if request.headers.get("content-type", "").split(";")[0] != "application/x-www-form-urlencoded":
            return login_page("Use the sign-in form.", 415)
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > 4096:
                return login_page("Request too large.", 413)
            body.extend(chunk)
        try:
            fields = parse_qs(body.decode(), max_num_fields=1, strict_parsing=True)
        except ValueError:
            return login_page("Invalid sign-in request.", 400)
        supplied = fields.get("password", [""])[0]
        try:
            await run_in_threadpool(
                enforce_rate_limit, "workspace:login", settings.auth_failure_limit_per_minute,
                settings.rate_limit_window_seconds, "Too many login attempts.", settings,
            )
        except HTTPException as exc:
            response = login_page("Sign-in temporarily unavailable. Try again later.", exc.status_code)
            response.headers.update(exc.headers or {})
            return response
        if not secrets.compare_digest(supplied.encode(), password.encode()):
            return login_page("Incorrect workspace password. Please try again.", 401)
        token = secrets.token_urlsafe(32)
        if len(sessions) >= MAX_SESSIONS:
            sessions.pop(next(iter(sessions)))
        sessions[session_digest(token)] = time.monotonic() + settings.workspace_session_seconds
        response = RedirectResponse("/", status_code=303)
        response.set_cookie(COOKIE, token, max_age=settings.workspace_session_seconds,
                            secure=True, httponly=True, samesite="strict", path="/")
        return response

    async def handle(request: Request, call_next):
        path = request.scope["path"]
        if path in {"/health", "/ready"} and request.method in {"GET", "HEAD"}:
            return await call_next(request)
        origin = request.headers.get("origin")
        same_origin = origin == "https://" + request.headers.get("host", "")
        if request.headers.get("sec-fetch-site") == "cross-site" and request.method != "GET":
            return JSONResponse({"detail": "Cross-site request denied."}, status_code=403)
        if request.method == "POST" and path == "/workspace/login":
            if not same_origin:
                return login_page("Sign in from the HTTPS workspace.", 403)
            return await sign_in(request)
        session = session_digest(request.cookies.get(COOKIE, ""))
        if sessions.get(session, 0) <= time.monotonic():
            sessions.pop(session, None)
            if path == "/" and request.method in {"GET", "HEAD"}:
                return login_page()
            return JSONResponse({"detail": "Workspace sign-in required."}, status_code=401,
                                headers={"X-Workspace-Login": "required"})
        if request.method == "POST" and path == "/workspace/logout" and same_origin:
            sessions.pop(session, None)
            response = RedirectResponse("/", status_code=303)
            response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="strict")
            return response
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            if request.headers.get("x-workspace-request") != "1" or (origin and not same_origin):
                return JSONResponse({"detail": "A workspace request is required."}, status_code=403)
        return await call_next(request)

    @app.middleware("http")
    async def workspace_login(request: Request, call_next):
        response = await handle(request, call_next)
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
            "form-action 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:"
        )
        response.headers["Cache-Control"] = "private, no-store"
        return response

    app.mount("/", StaticFiles(directory=PROJECT_ROOT / "frontend/dist", html=True), name="workspace")
    return app
