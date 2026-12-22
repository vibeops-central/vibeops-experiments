"""A signed-in user for the hidden tests."""
PASSWORD = "ValidPass1"


class Api:
    def __init__(self, client, email):
        self.client, self.email = client, email
        creds = {"email": email, "password": PASSWORD}
        self.id = client.post("/api/v1/auth/register", json=creds).json()["id"]
        token = client.post("/api/v1/auth/login", json=creds).json()["access_token"]
        self.headers = {"Authorization": f"Bearer {token}"}

    def __call__(self, method, path, expect=None, headers=None, **kw):
        r = self.client.request(
            method, "/api/v1" + path, headers={**self.headers, **(headers or {})}, **kw
        )
        if expect is None:
            return r
        assert r.status_code == expect, f"{method} {path}: {r.status_code} {r.text[:400]}"
        return r.json() if r.content else None
