from langgraph.graph import END, START, StateGraph

from agents.registry import AGENTS
from core.config import Settings
from orchestration.nodes import agent_node
from orchestration.state import ChatState


def build_graph(settings: Settings):
    builder = StateGraph(ChatState)
    for name, run_agent in AGENTS.items():
        builder.add_node(name, agent_node(run_agent, settings))
        builder.add_edge(name, END)
    builder.add_edge(START, next(iter(AGENTS)))
    return builder.compile()
