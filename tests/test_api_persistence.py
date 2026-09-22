import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from packages.api.app import create_app
from packages.api.store import make_engine, read_audit


def test_audit_visible_in_independent_connection_and_process(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path / 'ledger.db'}"
    with TestClient(create_app(tmp_path, url)) as client:
        response = client.post("/ask", json={"question": "Drop the orders table"})
        assert response.status_code == 200
        assert response.json()["status"] == "rejected"
        independent = make_engine(url)
        assert read_audit(independent)[0]["status"] == "rejected"
        independent.dispose()
        output = subprocess.check_output([
            sys.executable, "-c", "import json,sys; from packages.api.store import make_engine,read_audit; "
            "e=make_engine(sys.argv[1]); print(json.dumps(read_audit(e))); e.dispose()", url,
        ], text=True)
        assert json.loads(output)[0]["id"] == response.json()["audit_id"]
        assert client.post("/questions", json={"question": "How is retention?"}).json()["status"] == "saved"
        assert len(client.get("/audit").json()["rows"]) == 1
        assert client.get("/health").json()["audit_backend"] == "sqlite"
        preflight = client.options("/ask", headers={"Origin": "http://localhost:3007", "Access-Control-Request-Method": "POST"})
        assert preflight.headers["access-control-allow-origin"] == "http://localhost:3007"


def test_auth_and_validation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NORTHSTAR_API_TOKEN", "local-test-token")
    with TestClient(create_app(tmp_path, f"sqlite:///{tmp_path / 'audit.db'}")) as client:
        assert client.post("/ask", json={"question": "orders"}).status_code == 401
        headers = {"X-Northstar-Token": "local-test-token"}
        assert client.post("/ask", json={"question": "", "extra": True}, headers=headers).status_code == 422
        assert client.post("/ask", json={"question": "weather"}, headers=headers).json()["status"] == "refused"


@pytest.mark.postgres
def test_postgres_independent_connection(tmp_path: Path) -> None:
    url = os.getenv("NORTHSTAR_TEST_DATABASE_URL")
    if not url:
        pytest.skip("NORTHSTAR_TEST_DATABASE_URL is not configured")
    with TestClient(create_app(tmp_path, url)) as client:
        result = client.post("/ask", json={"question": "drop table orders"}).json()
    independent = make_engine(url)
    assert any(row["id"] == result["audit_id"] for row in read_audit(independent))
    independent.dispose()
