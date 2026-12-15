from collections.abc import Awaitable, Callable

from langgraph.graph.state import CompiledStateGraph

from orchestration.state import ChatState


def agent_node(
    agent: CompiledStateGraph,
) -> Callable[[ChatState], Awaitable[dict[str, str]]]:
    async def run(state: ChatState) -> dict[str, str]:
        result = await agent.ainvoke(
            {"messages": [{"role": "user", "content": state["message"]}]}
        )
        return {"answer": result["messages"][-1].text}

    return run
