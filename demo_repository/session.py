"""A deliberately small TTL session store for the sample application."""
import secrets
import time


class SessionStore:
    def __init__(self):
        self.sessions = {}

    def create(self, user_id, ttl_seconds=3600):
        if ttl_seconds <= 0:
            raise ValueError("Session lifetime must be positive")
        token = secrets.token_urlsafe(32)
        self.sessions[token] = {"user_id": user_id, "expires_at": time.time() + ttl_seconds}
        return token

    def get(self, token):
        session = self.sessions.get(token)
        if session is None:
            return None
        if session["expires_at"] <= time.time():
            self.sessions.pop(token, None)
            return None
        return session["user_id"]
