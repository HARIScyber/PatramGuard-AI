"""HTTPS, single-operator web workspace for container hosts."""

import secrets
from base64 import b64encode

from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.config import PROJECT_ROOT, get_settings
from backend.main import create_app
from backend.security.access_control import (
    Principal, get_admin_principal, get_current_principal, get_reviewer_principal,
)


def operator_dependency(role):
    def authenticated_operator():
        return Principal(subject="workspace-operator", role=role, auth_type="workspace")
    return authenticated_operator


def create_hosted_app():
    settings = get_settings()
    if settings.app_env != "production" or len(settings.admin_api_key) < 32:
        raise RuntimeError("Set APP_ENV=production and a random ADMIN_API_KEY of at least 32 characters.")
    expected = b"Basic " + b64encode(("operator:" + settings.admin_api_key).encode())
    app = create_app(credential_management=False)

    # All workspace routes share one operator identity after the outer login.
    for dependency, role in (
        (get_current_principal, "user"),
        (get_reviewer_principal, "reviewer"),
        (get_admin_principal, "administrator"),
    ):
        app.dependency_overrides[dependency] = operator_dependency(role)

    @app.middleware("http")
    async def workspace_login(request: Request, call_next):
        if request.url.path == "/health" and request.method in {"GET", "HEAD"}:
            return await call_next(request)
        credentials = request.headers.get("authorization", "").encode("latin-1")
        if not secrets.compare_digest(credentials, expected):
            return JSONResponse(
                {"detail": "Workspace sign-in required."}, status_code=401,
                headers={"WWW-Authenticate": 'Basic realm="PatramGuard workspace"', "Cache-Control": "no-store"},
            )
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            if (request.headers.get("x-workspace-request") != "1"
                    or request.headers.get("sec-fetch-site") == "cross-site"):
                return JSONResponse({"detail": "A workspace request is required."}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "private, no-store"
        return response

    app.mount("/", StaticFiles(directory=PROJECT_ROOT / "frontend/dist", html=True), name="workspace")
    return app
