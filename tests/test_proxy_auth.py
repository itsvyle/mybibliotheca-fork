from flask import Flask, redirect, session
from flask_login import LoginManager, UserMixin, current_user, login_required, logout_user

from app import proxy_auth


class ProxyUser(UserMixin):
    def __init__(self, user_id, email, is_active=True):
        self.id = user_id
        self.email = email
        self.active = is_active

    @property
    def is_active(self):
        return self.active


def make_app(monkeypatch, users, enabled=True, header=None, logout_url=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY="test-secret",
        PROXY_AUTH_ENABLED=enabled,
        PROXY_AUTH_HEADER=header or "Cf-Access-Authenticated-User-Email",
        PROXY_AUTH_LOGOUT_URL=logout_url,
        TESTING=True,
    )
    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = "login"
    login_manager.user_loader(lambda user_id: users.get(user_id))
    monkeypatch.setattr(
        proxy_auth,
        "_lookup_user",
        lambda email: next(
            (user for user in users.values() if user.email.casefold() == email.casefold()),
            None,
        ),
    )
    proxy_auth.register_proxy_auth(app)

    @app.get("/whoami")
    @login_required
    def whoami():
        return current_user.email

    @app.get("/login")
    def login():
        return "login"

    @app.get("/logout", endpoint="auth.logout")
    def logout():
        session.clear()
        logout_user()
        return redirect("/whoami")

    return app


def test_access_header_logs_in_existing_account(monkeypatch):
    user = ProxyUser("1", "reader@example.com")
    app = make_app(monkeypatch, {"1": user})

    response = app.test_client().get(
        "/whoami",
        headers={"Cf-Access-Authenticated-User-Email": "Reader@Example.com"},
    )

    assert response.status_code == 200
    assert response.get_data(as_text=True) == "reader@example.com"


def test_unknown_or_inactive_account_stays_unauthenticated(monkeypatch):
    inactive = ProxyUser("1", "inactive@example.com", is_active=False)
    app = make_app(monkeypatch, {"1": inactive})
    client = app.test_client()

    unknown = client.get(
        "/whoami",
        headers={"Cf-Access-Authenticated-User-Email": "missing@example.com"},
    )
    inactive_response = client.get(
        "/whoami",
        headers={"Cf-Access-Authenticated-User-Email": "inactive@example.com"},
    )

    assert unknown.status_code == 302
    assert inactive_response.status_code == 302


def test_existing_session_is_preserved_when_header_is_absent(monkeypatch):
    user = ProxyUser("1", "reader@example.com")
    app = make_app(monkeypatch, {"1": user})
    client = app.test_client()

    first = client.get(
        "/whoami",
        headers={"Cf-Access-Authenticated-User-Email": "reader@example.com"},
    )
    later = client.get("/whoami")

    assert first.status_code == 200
    assert later.status_code == 200
    assert later.get_data(as_text=True) == "reader@example.com"


def test_access_identity_change_switches_to_matching_account(monkeypatch):
    first_user = ProxyUser("1", "first@example.com")
    second_user = ProxyUser("2", "second@example.com")
    app = make_app(monkeypatch, {"1": first_user, "2": second_user})
    client = app.test_client()

    client.get(
        "/whoami",
        headers={"Cf-Access-Authenticated-User-Email": "first@example.com"},
    )
    changed_identity = client.get(
        "/whoami",
        headers={"Cf-Access-Authenticated-User-Email": "second@example.com"},
    )

    assert changed_identity.status_code == 200
    assert changed_identity.get_data(as_text=True) == "second@example.com"


def test_proxy_auth_can_be_disabled(monkeypatch):
    user = ProxyUser("1", "reader@example.com")
    app = make_app(monkeypatch, {"1": user}, enabled=False)

    response = app.test_client().get(
        "/whoami",
        headers={"Cf-Access-Authenticated-User-Email": "reader@example.com"},
    )

    assert response.status_code == 302


def test_custom_proxy_email_header(monkeypatch):
    user = ProxyUser("1", "reader@example.com")
    app = make_app(monkeypatch, {"1": user}, header="X-Proxy-User-Email")

    response = app.test_client().get(
        "/whoami",
        headers={"X-Proxy-User-Email": "reader@example.com"},
    )

    assert response.status_code == 200
    assert response.get_data(as_text=True) == "reader@example.com"


def test_logout_redirects_to_cloudflare_access_logout(monkeypatch):
    user = ProxyUser("1", "reader@example.com")
    logout_url = "https://team.cloudflareaccess.com/cdn-cgi/access/logout"
    app = make_app(monkeypatch, {"1": user}, logout_url=logout_url)
    client = app.test_client()

    client.get(
        "/whoami",
        headers={"Cf-Access-Authenticated-User-Email": "reader@example.com"},
    )
    response = client.get(
        "/logout",
        headers={"Cf-Access-Authenticated-User-Email": "reader@example.com"},
    )

    assert response.status_code == 302
    assert response.headers["Location"] == logout_url
