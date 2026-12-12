"""Optional authentication from a trusted reverse proxy identity header."""

from flask import Flask, request, session
from flask_login import current_user, login_user, logout_user


_DEFAULT_EMAIL_HEADER = "Cf-Access-Authenticated-User-Email"


def _lookup_user(email: str):
    from .services import user_service

    return user_service.get_user_by_email_sync(email)


def _normalized_email(email: str | None) -> str:
    return (email or "").strip().casefold()


def register_proxy_auth(app: Flask) -> None:
    """Register opt-in Cloudflare Access email authentication."""

    @app.before_request
    def authenticate_from_proxy():
        if not app.config.get("PROXY_AUTH_ENABLED", False):
            return None

        header_name = app.config.get("PROXY_AUTH_HEADER") or _DEFAULT_EMAIL_HEADER
        email = request.headers.get(header_name, "").strip()
        if not email:
            return None

        if current_user.is_authenticated:
            current_email = _normalized_email(getattr(current_user, "email", None))
            if current_email == _normalized_email(email) and current_user.is_active:
                return None

            # Do not retain a session or user-specific state across identities.
            session.clear()
            logout_user()

        user = _lookup_user(email)
        if user is not None and user.is_active:
            login_user(user)

        return None

    @app.after_request
    def redirect_proxy_logout_to_access(response):
        logout_url = app.config.get("PROXY_AUTH_LOGOUT_URL")
        if (
            app.config.get("PROXY_AUTH_ENABLED", False)
            and request.endpoint == "auth.logout"
            and logout_url
        ):
            response.status_code = 302
            response.headers["Location"] = logout_url
            response.set_data("")
        return response
