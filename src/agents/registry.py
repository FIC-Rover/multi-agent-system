from collections.abc import Awaitable, Callable

from agents.n8n.agent import run_n8n_agent
from core.config import Settings

type AgentRunner = Callable[[str, Settings], Awaitable[str]]

AGENTS: dict[str, AgentRunner] = {
    "n8n_workflow": run_n8n_agent,
}
