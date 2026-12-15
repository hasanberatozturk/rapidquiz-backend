import pytest
from django.core.exceptions import ImproperlyConfigured

from config.settings.env import env_bool, env_int, env_list, env_str


def test_env_str(monkeypatch):
    monkeypatch.setenv("RQ_X", "value")
    assert env_str("RQ_X") == "value"
    monkeypatch.delenv("RQ_X")
    assert env_str("RQ_X", default="fallback") == "fallback"
    with pytest.raises(ImproperlyConfigured):
        env_str("RQ_X", required=True)


@pytest.mark.parametrize(
    ("raw", "expected"), [("True", True), ("1", True), ("off", False), ("", False)]
)
def test_env_bool(monkeypatch, raw, expected):
    monkeypatch.setenv("RQ_B", raw)
    assert env_bool("RQ_B") is expected


def test_env_bool_rejects_garbage(monkeypatch):
    monkeypatch.setenv("RQ_B", "maybe")
    with pytest.raises(ImproperlyConfigured):
        env_bool("RQ_B")


def test_env_list(monkeypatch):
    monkeypatch.setenv("RQ_L", " a.com, b.com ,,")
    assert env_list("RQ_L") == ["a.com", "b.com"]
    monkeypatch.delenv("RQ_L")
    assert env_list("RQ_L", default=["x"]) == ["x"]


def test_env_int(monkeypatch):
    monkeypatch.setenv("RQ_I", "42")
    assert env_int("RQ_I", 1) == 42
    monkeypatch.setenv("RQ_I", "x")
    with pytest.raises(ImproperlyConfigured):
        env_int("RQ_I", 1)
