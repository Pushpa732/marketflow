"""Stops password guessing: after too many wrong passwords, wait before trying again."""
from django.core.cache import cache

MAX_FAILURES = 5
LOCK_SECONDS = 15 * 60


def _key(request, username):
    return f"login-failures:{request.META.get('REMOTE_ADDR', '')}:{username.strip().lower()}"


def is_locked(request, username):
    return cache.get(_key(request, username), 0) >= MAX_FAILURES


def add_failure(request, username):
    key = _key(request, username)
    cache.add(key, 0, LOCK_SECONDS)
    cache.incr(key)


def clear(request, username):
    cache.delete(_key(request, username))