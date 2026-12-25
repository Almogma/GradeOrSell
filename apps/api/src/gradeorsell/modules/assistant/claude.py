"""Claude, through Anthropic's own library."""

from collections.abc import Sequence
from typing import Any

import anthropic
import structlog
from anthropic.types.beta import BetaMessage, BetaMessageParam, BetaToolParam

from gradeorsell.modules.assistant.model import (
    Call,
    CallResult,
    Exchange,
    ModelRefusedError,
    ModelRejectedError,
    ModelUnavailableError,
    Reply,
    Tool,
)

log = structlog.get_logger("gradeorsell.assistant")

MAX_TOKENS = 16_000
TIMEOUT_SECONDS = 180.0


class Claude:
    def __init__(self, client: anthropic.Anthropic, model: str) -> None:
        self._client = client
        self._model = model

    @classmethod
    def with_key(cls, key: str, model: str) -> "Claude":
        return cls(anthropic.Anthropic(api_key=key, timeout=TIMEOUT_SECONDS), model)

    def start(
        self,
        instructions: str,
        tools: Sequence[Tool],
        earlier: Sequence[Exchange],
        question: str,
    ) -> "_ClaudeTalk":
        messages: list[BetaMessageParam] = []
        for exchange in earlier:
            messages.append({"role": "user", "content": exchange.question})
            messages.append({"role": "assistant", "content": exchange.answer})
        messages.append({"role": "user", "content": question})
        return _ClaudeTalk(
            self._client,
            self._model,
            instructions,
            [
                {"name": tool.name, "description": tool.description, "input_schema": tool.schema}
                for tool in tools
            ],
            messages,
        )


class _ClaudeTalk:
    """Only ever adds to the messages: Claude checks that its own past is unchanged."""

    def __init__(
        self,
        client: anthropic.Anthropic,
        model: str,
        instructions: str,
        tools: list[BetaToolParam],
        messages: list[BetaMessageParam],
    ) -> None:
        self._client = client
        self._model = model
        self._instructions = instructions
        self._tools = tools
        self._messages = messages

    def next(self, results: Sequence[CallResult] = ()) -> Reply:
        if results:
            self._messages.append(
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": result.call_id,
                            "content": result.text,
                            "is_error": result.is_error,
                        }
                        for result in results
                    ],
                }
            )
        message = self._send()
        self._messages.append({"role": "assistant", "content": message.content})
        if message.stop_reason == "refusal":
            raise ModelRefusedError
        # At any other stop, a call can be cut off and must not run.
        if message.stop_reason not in ("tool_use", "end_turn"):
            log.warning("model_stopped", reason=message.stop_reason)
            raise ModelUnavailableError
        usage = message.usage
        return Reply(
            text="\n\n".join(block.text for block in message.content if block.type == "text"),
            calls=[
                Call(block.id, block.name, block.input)
                for block in message.content
                if block.type == "tool_use" and message.stop_reason == "tool_use"
            ],
            input_tokens=usage.input_tokens
            + (usage.cache_read_input_tokens or 0)
            + (usage.cache_creation_input_tokens or 0),
            output_tokens=usage.output_tokens,
        )

    def _send(self) -> BetaMessage:
        try:
            return self._client.beta.messages.create(
                model=self._model,
                max_tokens=MAX_TOKENS,
                system=self._instructions,
                tools=self._tools,
                messages=self._messages,
                cache_control={"type": "ephemeral"},
                output_config={"effort": "medium"},
                # When a safety filter stops a harmless question, another model answers it.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except (
            anthropic.AuthenticationError,
            anthropic.PermissionDeniedError,
            anthropic.NotFoundError,
            anthropic.BadRequestError,
        ) as error:
            log.error("model_rejected", status=error.status_code, kind=_kind(error.body))
            raise ModelRejectedError from error
        except anthropic.APIStatusError as error:
            log.warning("model_failed", status=error.status_code, kind=_kind(error.body))
            raise ModelUnavailableError from error
        except anthropic.APIConnectionError as error:
            log.warning("model_unreachable")
            raise ModelUnavailableError from error


def _kind(body: Any) -> str | None:
    """The type of the error. Its text could repeat parts of the question."""
    error = body.get("error") if isinstance(body, dict) else None
    return str(error.get("type")) if isinstance(error, dict) else None
