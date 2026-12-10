from conftest import API, register


def test_password_reset_flow(client):
    register(client, email="p@example.com", password="OldPassword1!", role="patient", full_name="P", first_name="P", last_name="X")
    f = client.post(f"{API}/auth/forgot-password", json={"email": "p@example.com"}).json()
    assert f["status"].startswith("if an account exists")
    token = f["demo_reset_token"]  # non-production local
    r = client.post(f"{API}/auth/reset-password", json={"token": token, "new_password": "NewPassword1!"})
    assert r.status_code == 200
    # old password no longer works
    assert client.post(f"{API}/auth/login", json={"email": "p@example.com", "password": "OldPassword1!"}).status_code == 401
    assert client.post(f"{API}/auth/login", json={"email": "p@example.com", "password": "NewPassword1!"}).status_code == 200
    # token can't be reused
    assert client.post(f"{API}/auth/reset-password", json={"token": token, "new_password": "AnotherPass1!"}).status_code == 400


def test_forgot_password_no_enumeration(client):
    r = client.post(f"{API}/auth/forgot-password", json={"email": "nobody@example.com"}).json()
    assert "demo_reset_token" not in r
    assert r["status"].startswith("if an account exists")
