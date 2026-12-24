from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_protected_routes_reject_unauthenticated():
    assert client.get("/api/stats").status_code in (401, 403)
    assert client.delete("/api/members/1").status_code in (401, 403)
