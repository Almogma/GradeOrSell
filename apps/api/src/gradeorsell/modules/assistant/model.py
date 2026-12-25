"""What the assistant needs from a language model. Each supplier has its own adapter."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol


class ModelUnavailableError(Exception):
    """The supplier did not answer. Trying again later can help."""


class ModelRejectedError(Exception):
    """The supplier does not accept the key, the account or the request."""


class ModelRefusedError(Exception):
    """The model declined to answer this question."""


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    schema: dict[str, Any]


@dataclass(frozen=True)
class Call:
    id: str
    name: str
    arguments: Any


@dataclass(frozen=True)
class CallResult:
    call_id: str
    text: str
    is_error: bool = False


@dataclass(frozen=True)
class Exchange:
    question: str
    answer: str


@dataclass(frozen=True)
class Reply:
    """Either calls to make, or the text of the answer."""

    text: str
    calls: list[Call] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0


class Talk(Protocol):
    def next(self, results: Sequence[CallResult] = ()) -> Reply:
        """The first call has no results. Every later one answers all calls of the last reply."""


class LanguageModel(Protocol):
    def start(
        self,
        instructions: str,
        tools: Sequence[Tool],
        earlier: Sequence[Exchange],
        question: str,
    ) -> Talk: ...
