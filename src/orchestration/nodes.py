from collections.abc import Awaitable, Callable

from agents.registry import AgentRunner
from core.config import Settings
from orchestration.state import ChatState


def agent_node(
    run_agent: AgentRunner, settings: Settings
) -> Callable[[ChatState], Awaitable[dict[str, str]]]:
    async def run(state: ChatState) -> dict[str, str]:
        return {"answer": await run_agent(state["message"], settings)}

    return run
