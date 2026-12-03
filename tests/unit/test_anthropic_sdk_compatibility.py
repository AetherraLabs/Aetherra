"""Provider request contracts exercised against the installed Anthropic SDK."""

# Standard library imports
import json
from contextlib import AsyncExitStack
from functools import partial

# Third party imports
import anthropic
import httpx2
import pytest
import pytest_asyncio

ANTHROPIC_TEST_KEY = "test-key"


@pytest_asyncio.fixture
async def claude_messages(monkeypatch, tmp_path, request):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ANTHROPIC_API_KEY", ANTHROPIC_TEST_KEY)
    for name in (
        "ANTHROPIC_AUTH_TOKEN",
        "ANTHROPIC_BASE_URL",
        "ANTHROPIC_CONFIG_DIR",
        "ANTHROPIC_CONFIG_FILE",
        "ANTHROPIC_PROFILE",
        "AETHERRA_ANTHROPIC_MODEL",
    ):
        monkeypatch.delenv(name, raising=False)

    reply_text = getattr(request, "param", ("First", " second"))
    stop_reason = (
        "end_turn" if any(part.strip() for part in reply_text) else "max_tokens"
    )
    requests = []

    def send(request):
        assert request.url == httpx2.URL("https://api.anthropic.com/v1/messages")
        assert request.method == "POST"
        uses_synthetic_key = (
            request.headers.get("authorization") == f"Bearer {ANTHROPIC_TEST_KEY}"
        )
        assert uses_synthetic_key
        assert request.headers["anthropic-version"] == "2026-10-21"
        payload = json.loads(request.content)
        assert "temperature" not in payload
        assert "thinking" not in payload
        requests.append(payload)
        return httpx2.Response(
            200,
            json={
                "id": "msg_synthetic",
                "type": "message",
                "role": "assistant",
                "model": payload["model"],
                "content": [
                    {
                        "type": "thinking",
                        "thinking": "synthetic",
                        "signature": "fixture",
                    },
                    *({"type": "text", "text": part} for part in reply_text),
                ],
                "stop_reason": stop_reason,
                "stop_sequence": None,
                "usage": {
                    "input_tokens": 3,
                    "output_tokens": (
                        payload["max_tokens"] if stop_reason == "max_tokens" else 4
                    ),
                },
            },
        )

    async with AsyncExitStack() as stack:
        transport = httpx2.MockTransport(send)
        sync_http = stack.enter_context(httpx2.Client(transport=transport))
        async_http = await stack.enter_async_context(
            httpx2.AsyncClient(transport=transport)
        )
        for name, client in (
            ("Anthropic", sync_http),
            ("Client", sync_http),
            ("AsyncAnthropic", async_http),
        ):
            monkeypatch.setattr(
                anthropic, name, partial(getattr(anthropic, name), http_client=client)
            )
        yield requests


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("override", "expected_model"),
    [(None, "claude-haiku-4-5-20251001"), ("claude-synthetic", "claude-synthetic")],
)
async def test_claude_reasoning_honors_model_selection(
    claude_messages, monkeypatch, override, expected_model
):
    # Aetherra imports
    from Aetherra.aetherra_core.cognitive.reasoning_providers import AnthropicProvider

    if override is not None:
        monkeypatch.setenv("AETHERRA_ANTHROPIC_MODEL", override)

    result = await AnthropicProvider().reason("Reason about this")

    assert result.text == "First second"
    assert len(claude_messages) == 1
    assert claude_messages[0]["model"] == expected_model
    assert claude_messages[0]["messages"] == [
        {"role": "user", "content": "Reason about this"}
    ]


@pytest.mark.asyncio
async def test_claude_manager_uses_selected_model(claude_messages):
    # Aetherra imports
    from Aetherra.core.multi_llm_manager import (
        AnthropicProvider,
        LLMConfig,
        LLMProvider,
    )

    config = LLMConfig(LLMProvider.ANTHROPIC, "claude-synthetic")
    text = await AnthropicProvider().generate(config, "Answer this", max_tokens=25)

    assert text == "First second"
    assert len(claude_messages) == 1
    assert claude_messages[0]["model"] == "claude-synthetic"
    assert claude_messages[0]["max_tokens"] == 25
    assert claude_messages[0]["messages"] == [
        {"role": "user", "content": "Answer this"}
    ]


@pytest.mark.asyncio
async def test_claude_narrator_keeps_system_prompt_separate(claude_messages):
    # Aetherra imports
    from Aetherra.aetherra_core.memory.narrator.llm_narrator import LLMEnhancedNarrator

    narrator = LLMEnhancedNarrator("anthropic", api_key=ANTHROPIC_TEST_KEY)
    text = await narrator._generate_llm_narrative(
        {"system_prompt": "Tell a story", "user_prompt": "Recall {subject}"},
        {"subject": "the demo"},
    )

    assert text == "First second"
    assert len(claude_messages) == 1
    assert claude_messages[0]["model"] == "claude-sonnet-5-5"
    assert claude_messages[0]["system"] == "Tell a story"
    assert claude_messages[0]["messages"] == [
        {"role": "user", "content": "Recall the demo"}
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("anthropic_config", "expected_model"),
    [({}, "claude-sonnet-5-5"), ({"model": "claude-synthetic"}, "claude-synthetic")],
)
async def test_lyrixa_claude_async_request_uses_configured_or_default_model(
    claude_messages, monkeypatch, anthropic_config, expected_model
):
    # Aetherra imports
    from Aetherra.lyrixa.intelligence.lyrixa_full_intelligence import (
        LyrixaIntelligenceCore,
    )

    monkeypatch.setattr(
        LyrixaIntelligenceCore,
        "_load_config",
        lambda self: {"anthropic": anthropic_config},
    )
    intelligence = LyrixaIntelligenceCore()
    await intelligence._init_anthropic_provider()

    async def build_messages(**kwargs):
        return [{"role": "user", "content": "Lyrixa prompt"}]

    monkeypatch.setattr(intelligence, "_build_messages", build_messages)
    text = await intelligence._generate_anthropic_response(
        intelligence.providers["anthropic"], "Lyrixa prompt", {}, [], "Fallback prompt"
    )

    assert text == "First second"
    assert len(claude_messages) == 1
    assert claude_messages[0]["model"] == expected_model
    assert claude_messages[0]["messages"] == [
        {"role": "user", "content": "Lyrixa prompt"}
    ]
    assert "system" not in claude_messages[0]


no_visible_reply = pytest.mark.parametrize(
    "claude_messages",
    [(), (" \n\t",)],
    indirect=True,
    ids=["thinking-only", "whitespace-answer"],
)


@pytest.mark.asyncio
@no_visible_reply
async def test_claude_reasoning_uses_error_result_when_no_text(claude_messages):
    # Aetherra imports
    from Aetherra.aetherra_core.cognitive.reasoning_providers import AnthropicProvider

    result = await AnthropicProvider().reason("Reason about this")

    assert result.text.startswith("[anthropic:error:")
    assert result.confidence == 0.4
    assert len(claude_messages) == 1


@pytest.mark.asyncio
@no_visible_reply
async def test_claude_manager_rejects_missing_visible_text(claude_messages):
    # Aetherra imports
    from Aetherra.core.multi_llm_manager import (
        AnthropicProvider,
        LLMConfig,
        LLMProvider,
    )

    config = LLMConfig(LLMProvider.ANTHROPIC, "claude-sonnet-5-5")
    with pytest.raises(Exception, match="anthropic_response_empty"):
        await AnthropicProvider().generate(config, "Answer this", max_tokens=25)

    assert len(claude_messages) == 1
    assert claude_messages[0]["max_tokens"] == 25


@pytest.mark.asyncio
@no_visible_reply
async def test_claude_narrator_uses_template_when_no_text(claude_messages):
    # Aetherra imports
    from Aetherra.aetherra_core.memory.narrator.llm_narrator import LLMEnhancedNarrator

    narrator = LLMEnhancedNarrator("anthropic", api_key=ANTHROPIC_TEST_KEY)
    text = await narrator._generate_llm_narrative(
        {"system_prompt": "Tell a story", "user_prompt": "Recall {subject}"},
        {"subject": "the demo"},
    )

    assert "Enhanced Template Response" in text
    assert "Recall the demo" in text
    assert len(claude_messages) == 1
    assert claude_messages[0]["max_tokens"] == 1000


@pytest.mark.asyncio
@no_visible_reply
async def test_lyrixa_claude_returns_error_on_missing_visible_text(claude_messages):
    # Aetherra imports
    from Aetherra.lyrixa.intelligence.lyrixa_full_intelligence import (
        LyrixaIntelligenceCore,
    )

    intelligence = LyrixaIntelligenceCore()
    await intelligence._init_anthropic_provider()
    intelligence.active_provider = "anthropic"

    text = await intelligence._generate_response("Lyrixa prompt", {}, [])

    assert text == "I encountered an error while processing your message."
    assert len(claude_messages) == 1
    assert claude_messages[0]["max_tokens"] == 1000
