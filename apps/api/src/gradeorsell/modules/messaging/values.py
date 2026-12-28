"""What is sent, whichever way it goes."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Message:
    title: str
    body: str
    url: str
