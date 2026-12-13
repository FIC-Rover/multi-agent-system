from typing import NotRequired, TypedDict


class ChatState(TypedDict):
    message: str
    answer: NotRequired[str]
