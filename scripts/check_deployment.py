"""Check the public hosted deployment without sending any credentials."""

import argparse
import re

import httpx


def verify_deployment(client, revision):
    if not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("Expected the full Git commit SHA")
    page = client.get("/")
    if "www-authenticate" in page.headers:
        raise RuntimeError("Unexpected browser authentication challenge; check the Render deployment and proxy.")
    if page.status_code != 200 or 'action="/workspace/login"' not in page.text or 'type="password"' not in page.text:
        raise RuntimeError("Workspace sign-in form not found.")
    with client.stream("GET", "/api/v1/documents") as denied:
        if denied.status_code != 401 or denied.headers.get("X-Workspace-Login") != "required":
            raise RuntimeError("Anonymous API access did not return the expected login requirement.")
    response = client.get("/ready")
    if response.status_code != 200 or response.json().get("status") != "ready":
        raise RuntimeError("Deployment is not ready.")
    if response.json().get("revision") != revision:
        raise RuntimeError("Running revision is missing or does not match the expected Git commit.")
    print(f"Verified sign-in form, anonymous API denial and readiness for {revision}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    args = parser.parse_args()
    with httpx.Client(base_url="https://patramguard-ai.onrender.com", timeout=90,
                      headers={"Cache-Control": "no-cache"}, follow_redirects=False) as workspace:
        try:
            verify_deployment(workspace, args.revision)
        except (httpx.HTTPError, RuntimeError, ValueError) as error:
            raise SystemExit(str(error)) from None
