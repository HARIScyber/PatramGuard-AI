"""Exercise an isolated release container over its internal loopback port."""

import os

import httpx


def check_workspace(client):
    documents = "/api/v1/documents"
    if client.get("/ready").raise_for_status().json()["status"] != "ready":
        raise RuntimeError("Workspace dependencies are unavailable")
    if client.get(documents).status_code != 401:
        raise RuntimeError("Expected anonymous access to be denied")
    page = client.get("/").raise_for_status()
    if 'type="password"' not in page.text or "www-authenticate" in page.headers:
        raise RuntimeError("Missing workspace sign-in page")
    login = client.post("/workspace/login", data={"password": os.environ["WORKSPACE_PASSWORD"]})
    if login.status_code != 303 or "secure" not in login.headers.get("set-cookie", "").lower():
        raise RuntimeError("Expected a secure session after login")
    client.headers["Cookie"] = "__Host-patramguard=" + login.cookies["__Host-patramguard"]
    if 'id="root"' not in client.get("/").raise_for_status().text:
        raise RuntimeError("Missing React frontend")
    sample = client.get("/samples/invoice.pdf").raise_for_status()
    client.headers["X-Workspace-Request"] = "1"
    status = client.get("/api/v1/system/status").raise_for_status().json()["model"]
    if status["is_mock"]:
        check = client.post("/api/v1/system/patram/verify").raise_for_status().json()
        if check["state"] != "blocked" or status["verification"]["state"] != "blocked":
            raise RuntimeError("A test reader must not activate Patram inference")
    task = {"task": "invoice_extraction"}
    upload = client.post(
        documents + "/upload", params={**task, "auto_process": "false"},
        files={"file": ("invoice.pdf", sample.content, "application/pdf")},
    ).raise_for_status()
    document = documents + "/" + upload.json()["document_id"]
    client.post(document + "/extract", json=task).raise_for_status()
    evidence = client.get(document + "/evidence").raise_for_status().json()
    if not any(
        item["ocr_executed"] is True and not item.get("ocr_error_code")
        and not item.get("ocr_error") and (item.get("ocr_text") or "").strip()
        for item in evidence["evidence_items"]
    ):
        raise RuntimeError("Sample did not produce successful, nonempty OCR evidence")
    if client.post("/workspace/logout").status_code != 303 or client.get(documents).status_code != 401:
        raise RuntimeError("Workspace session was not revoked")
    print("Login, frontend, upload, extraction, OCR evidence and logout passed.")


if __name__ == "__main__":
    with httpx.Client(
        base_url="http://127.0.0.1:8000", trust_env=False, timeout=180,
        headers={"Host": "workspace.test", "Origin": "https://workspace.test"},
    ) as workspace:
        check_workspace(workspace)
