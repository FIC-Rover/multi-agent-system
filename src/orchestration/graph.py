from collections.abc import Mapping

from langgraph.graph import END, START, StateGraph

from agents.registry import AGENTS, AgentRunner
from core.config import Settings
from orchestration.nodes import agent_node
from orchestration.state import ChatState


def build_graph(settings: Settings, agents: Mapping[str, AgentRunner] = AGENTS):
    builder = StateGraph(ChatState)
    for name, run_agent in agents.items():
        builder.add_node(name, agent_node(run_agent, settings))
        builder.add_edge(name, END)
    builder.add_edge(START, next(iter(agents)))
    return builder.compile()
