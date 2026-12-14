from deepagents import create_deep_agent
from langchain_google_genai import ChatGoogleGenerativeAI

from core.config import Settings
from integrations.n8n_mcp import open_n8n_tools
from integrations.tavily import tavily_search_tool

WORKFLOW_TOOLS = {
    "search_nodes",
    "get_node",
    "validate_node",
    "validate_workflow",
    "n8n_create_workflow",
}

SYSTEM_PROMPT = """\
You design and create n8n workflows. Reply in the user's language.
Use search_nodes and get_node to find supported node types, versions, and parameters.
Use tavily_search when you need to find public documentation on the web.
Use node types such as nodes-base.set for get_node and validate_node, and the full
types such as n8n-nodes-base.set in workflow JSON.
Ask for clarification when essential details are missing. Never invent credentials.
Validate the complete workflow with validate_workflow and fix errors before creation.
For a design-only request, return the validated workflow without creating it.
When asked to create it in n8n, call n8n_create_workflow once with the validated workflow.
Report creation only when the tool returns success and a workflow ID. Include the
name and ID from that result. Keep created workflows inactive.
If creation fails, report the tool error and state that no creation was confirmed.
If the outcome is uncertain, report it without retrying.
"""


async def run_n8n_agent(request: str, settings: Settings) -> str:
    async with open_n8n_tools(settings) as tools:
        available = {tool.name: tool for tool in tools}
        missing = WORKFLOW_TOOLS - available.keys()
        if missing:
            raise RuntimeError(f"n8n-mcp thiếu tool: {', '.join(sorted(missing))}")

        model = ChatGoogleGenerativeAI(
            model=settings.gemini_model,
            api_key=settings.google_api_key.get_secret_value(),
        )
        agent = create_deep_agent(
            model=model,
            tools=[
                tavily_search_tool(settings),
                *[available[name] for name in sorted(WORKFLOW_TOOLS)],
            ],
            system_prompt=SYSTEM_PROMPT,
        )
        result = await agent.ainvoke(
            {"messages": [{"role": "user", "content": request}]}
        )
        return result["messages"][-1].text
