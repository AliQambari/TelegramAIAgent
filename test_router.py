import asyncio

from core.router import (
    CORE_TOOLS,
    _keyword_route,
    get_agent_tools,
    route_to_agents,
    route_to_agents_with_meta,
)
from core.tool_schemas import TOOLS


class _DummyCompletions:
    def __init__(self, content: str):
        self._content = content

    def create(self, **_kwargs):
        class _Message:
            def __init__(self, content: str):
                self.content = content

        class _Choice:
            def __init__(self, content: str):
                self.message = _Message(content)

        class _Response:
            def __init__(self, content: str):
                self.choices = [_Choice(content)]

        return _Response(self._content)


class _DummyChat:
    def __init__(self, content: str):
        self.completions = _DummyCompletions(content)


class _DummyOpenAI:
    def __init__(self, content: str):
        self.chat = _DummyChat(content)


def test_keyword_route_priority_drive_first():
    routed = _keyword_route("please upload this to drive and list drive folders")
    assert routed
    assert routed[0] == "drive"


def test_keyword_route_short_greeting_to_messages():
    assert _keyword_route("hello") == ["messages"]


def test_keyword_route_multi_intent_ranked():
    routed = _keyword_route("translate this and send message to @john")
    assert "utility" in routed
    assert "messages" in routed


def test_keyword_route_username_routes_contacts_and_messages():
    routed = _keyword_route("send a message to @purplepuzzle and pin it")
    assert "messages" in routed
    assert "contacts" in routed


def test_keyword_route_cross_chat_bot_flow_includes_contacts():
    routed = _keyword_route(
        "go to Summarizer bot then send /start and forward what it says here"
    )
    assert "messages" in routed
    assert "contacts" in routed


def test_keyword_route_step_by_step_bot_flow_includes_executor_and_contacts():
    routed = _keyword_route(
        "do it step by step, go to summarizer bot, send /start, bring response here"
    )
    assert "executor" in routed
    assert "contacts" in routed


def test_keyword_route_chat_inventory_prefers_contacts():
    routed = _keyword_route("from my chat list find ali")
    assert "contacts" in routed


def test_keyword_route_contact_inventory_prefers_contacts():
    routed = _keyword_route("list my contacts")
    assert "contacts" in routed


def test_keyword_route_remove_this_task_prefers_schedule():
    routed = _keyword_route("remove this task")
    assert routed
    assert routed[0] == "schedule"


def test_keyword_route_observability_priority():
    routed = _keyword_route("run health check and give me diagnostics")
    assert routed
    assert routed[0] == "observability"


def test_keyword_route_chatmember_usernames_routes_groups():
    routed = _keyword_route("list the usernames of chatmembers")
    assert routed
    assert routed[0] == "groups"


def test_keyword_route_workflow_priority():
    routed = _keyword_route("do this step by step as a workflow")
    assert routed
    assert routed[0] == "workflow"


def test_keyword_route_documents_ocr():
    routed = _keyword_route("extract text with ocr from this pdf")
    assert "documents" in routed


def test_keyword_route_documents_extract_the_text_phrase():
    routed = _keyword_route("extract the text from this image")
    assert "documents" in routed


def test_route_to_agents_llm_fallback_parses_lines():
    dummy = _DummyOpenAI("internet\nmemory,unknown")
    routed = asyncio.run(route_to_agents("totally ambiguous request", dummy, "test-model"))
    assert routed == ["internet", "memory"]


def test_route_to_agents_with_meta_keyword():
    dummy = _DummyOpenAI("messages")
    routed = asyncio.run(
        route_to_agents_with_meta("list my chats and find ali", dummy, "test-model")
    )
    assert routed["method"] == "keyword"
    assert "contacts" in routed["agents"]


def test_get_agent_tools_includes_core_tools():
    selected = get_agent_tools(["utility"], TOOLS)
    names = {item["function"]["name"] for item in selected}
    for core_tool in CORE_TOOLS:
        assert core_tool in names
    assert "translate_text" in names
