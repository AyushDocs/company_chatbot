from __future__ import annotations

import pytest

from auth.models import AuthLevel, AuthContext


def test_auth_level_ordering():
    assert AuthLevel.PUBLIC < AuthLevel.INTERNAL < AuthLevel.CONFIDENTIAL
    assert AuthLevel.CONFIDENTIAL < AuthLevel.RESTRICTED < AuthLevel.CLASSIFIED


def test_auth_level_values():
    assert AuthLevel.PUBLIC.value == 0
    assert AuthLevel.INTERNAL.value == 1
    assert AuthLevel.CONFIDENTIAL.value == 2
    assert AuthLevel.RESTRICTED.value == 3
    assert AuthLevel.CLASSIFIED.value == 4


def test_auth_context_creation():
    ctx = AuthContext(user_id="test_user", level=AuthLevel.CONFIDENTIAL, roles=["manager"])
    assert ctx.user_id == "test_user"
    assert ctx.level == AuthLevel.CONFIDENTIAL
    assert "manager" in ctx.roles
    assert ctx.is_anonymous is False


def test_anonymous_context():
    ctx = AuthContext(user_id="anonymous", level=AuthLevel.PUBLIC, roles=[])
    assert ctx.is_anonymous is True
