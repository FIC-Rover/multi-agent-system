from deepagents import create_deep_agent
from langchain_google_genai import ChatGoogleGenerativeAI

from core.config import Settings
from integrations.tavily import tavily_search_tool

SYSTEM_PROMPT = (
    "You are a helpful assistant. Answer in the user's language. "
    "Use web search when needed for current or external information. "
    "Exclude secrets and private data from search queries."
)


def build_base_agent(settings: Settings):
    model = ChatGoogleGenerativeAI(
        model=settings.model,
        api_key=settings.api_key,
    )

    return create_deep_agent(
        model=model,
        tools=[tavily_search_tool(settings.tavily_api_key)],
        system_prompt=SYSTEM_PROMPT,
    )
