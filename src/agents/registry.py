from collections.abc import Callable

from langgraph.graph.state import CompiledStateGraph

from agents.base import build_base_agent
from core.config import Settings

type AgentFactory = Callable[[Settings], CompiledStateGraph]

AGENTS: dict[str, AgentFactory] = {
    "base": build_base_agent,
}
