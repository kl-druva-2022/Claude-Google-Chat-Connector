from google_chat_connector.hosted_search import build_search_args


def test_build_args_with_known_schema_uses_filter_and_parent():
    props = {
        "filter": {"type": "string"},
        "parent": {"type": "string"},
        "pageSize": {"type": "integer"},
        "pageToken": {"type": "string"},
    }
    args = build_search_args(props, "tasks AND is_unread()", 25, None)
    assert args["filter"] == "tasks AND is_unread()"
    assert args["parent"] == "spaces/-"
    assert args["pageSize"] == 25
    assert "pageToken" not in args


def test_build_args_prefers_query_alias_when_present():
    props = {"query": {"type": "string"}}
    args = build_search_args(props, "budget", None, None)
    assert args["query"] == "budget"
    # No parent property in schema -> don't invent one.
    assert "parent" not in args


def test_build_args_snake_case_paging():
    props = {"filter": {}, "page_size": {}, "page_token": {}}
    args = build_search_args(props, "x", 10, "tok")
    assert args["page_size"] == 10
    assert args["page_token"] == "tok"


def test_build_args_unknown_schema_falls_back_to_defaults():
    args = build_search_args({}, "hello", 50, "next")
    assert args["filter"] == "hello"
    assert args["parent"] == "spaces/-"
    assert args["pageSize"] == 50
    assert args["pageToken"] == "next"
