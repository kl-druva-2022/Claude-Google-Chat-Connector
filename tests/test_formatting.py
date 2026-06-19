from google_chat_connector.formatting import (
    build_time_filter,
    message_matches,
    message_text,
    summarize_message,
    summarize_space,
)


def test_build_time_filter_both_bounds():
    f = build_time_filter("2024-01-01T00:00:00Z", "2024-02-01T00:00:00Z")
    assert f == (
        'createTime > "2024-01-01T00:00:00Z" AND '
        'createTime < "2024-02-01T00:00:00Z"'
    )


def test_build_time_filter_single_bound():
    assert build_time_filter("2024-01-01T00:00:00Z", None) == (
        'createTime > "2024-01-01T00:00:00Z"'
    )
    assert build_time_filter(None, "2024-01-01T00:00:00Z") == (
        'createTime < "2024-01-01T00:00:00Z"'
    )


def test_build_time_filter_no_bounds():
    assert build_time_filter(None, None) is None


def test_message_text_prefers_text_then_fallbacks():
    assert message_text({"text": "hi"}) == "hi"
    assert message_text({"formattedText": "*hi*"}) == "*hi*"
    assert message_text({"argumentText": "arg"}) == "arg"
    assert message_text({}) == ""


def test_message_matches_is_case_insensitive():
    msg = {"text": "Quarterly Planning Notes"}
    assert message_matches(msg, "planning")
    assert message_matches(msg, "PLANNING")
    assert not message_matches(msg, "budget")


def test_summarize_message():
    msg = {
        "name": "spaces/A/messages/B",
        "thread": {"name": "spaces/A/threads/T"},
        "sender": {"name": "users/123", "displayName": "Ada", "type": "HUMAN"},
        "createTime": "2024-01-01T00:00:00Z",
        "text": "hello",
    }
    out = summarize_message(msg, "spaces/A")
    assert out["space"] == "spaces/A"
    assert out["sender"]["displayName"] == "Ada"
    assert out["thread"] == "spaces/A/threads/T"
    assert out["text"] == "hello"


def test_summarize_space():
    out = summarize_space(
        {"name": "spaces/A", "displayName": "Eng", "spaceType": "SPACE", "extra": 1}
    )
    assert out == {
        "name": "spaces/A",
        "displayName": "Eng",
        "spaceType": "SPACE",
        "singleUserBotDm": None,
        "spaceHistoryState": None,
    }
