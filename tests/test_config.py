import pytest

from google_chat_connector.config import DEFAULT_SCOPES, load_settings


def test_defaults_from_empty_env():
    s = load_settings(environ={})
    assert s.credentials_path.name == "credentials.json"
    assert s.token_path.name == "token.json"
    assert s.credentials_json is None
    assert s.token_json is None
    assert s.scopes == DEFAULT_SCOPES
    assert s.oauth_port == 0
    assert s.page_size == 100
    assert s.max_scan == 1000
    assert s.server_name == "google-chat"


def test_overrides_and_inline_secrets():
    env = {
        "GOOGLE_CHAT_CREDENTIALS": "/tmp/cred.json",
        "GOOGLE_CHAT_TOKEN_JSON": '{"token": "x"}',
        "GOOGLE_CHAT_OAUTH_PORT": "8765",
        "GOOGLE_CHAT_PAGE_SIZE": "50",
        "GOOGLE_CHAT_MAX_SCAN": "250",
        "GOOGLE_CHAT_SERVER_NAME": "chat-review",
    }
    s = load_settings(environ=env)
    assert str(s.credentials_path) == "/tmp/cred.json"
    assert s.has_inline_token is True
    assert s.has_inline_credentials is False
    assert s.oauth_port == 8765
    assert s.page_size == 50
    assert s.max_scan == 250
    assert s.server_name == "chat-review"


def test_scopes_are_space_separated():
    env = {"GOOGLE_CHAT_SCOPES": "  scope.a   scope.b  "}
    s = load_settings(environ=env)
    assert s.scopes == ("scope.a", "scope.b")


def test_blank_values_fall_back_to_defaults():
    env = {"GOOGLE_CHAT_SERVER_NAME": "   ", "GOOGLE_CHAT_MAX_SCAN": ""}
    s = load_settings(environ=env)
    assert s.server_name == "google-chat"
    assert s.max_scan == 1000


def test_bad_int_raises():
    with pytest.raises(ValueError):
        load_settings(environ={"GOOGLE_CHAT_PAGE_SIZE": "lots"})


def test_describe_never_leaks_inline_secrets():
    env = {
        "GOOGLE_CHAT_CREDENTIALS_JSON": '{"installed": {"client_id": "secret"}}',
        "GOOGLE_CHAT_TOKEN_JSON": '{"refresh_token": "secret"}',
    }
    described = load_settings(environ=env).describe()
    blob = repr(described)
    assert "secret" not in blob
    assert described["credentials_source"] == "inline (GOOGLE_CHAT_CREDENTIALS_JSON)"
    assert described["token_source"] == "inline (GOOGLE_CHAT_TOKEN_JSON)"
