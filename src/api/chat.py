from typing import Annotated

from fastapi import APIRouter, Request
from pydantic import BaseModel, StringConstraints

router = APIRouter()


class ChatRequest(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ChatResponse(BaseModel):
    answer: str


@router.post("/chat")
async def chat(body: ChatRequest, request: Request) -> ChatResponse:
    result = await request.app.state.graph.ainvoke({"message": body.message})
    return ChatResponse(answer=result["answer"])
