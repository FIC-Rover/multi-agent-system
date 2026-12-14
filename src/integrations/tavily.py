import httpx
from langchain.tools import tool

from core.config import Settings


def tavily_search_tool(settings: Settings):
    @tool
    async def tavily_search(query: str) -> list[dict] | str:
        """Search the public web with Tavily. Use queries without secrets or private data."""
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.post(
                    "https://api.tavily.com/search",
                    headers={
                        "Authorization": f"Bearer {settings.tavily_api_key.get_secret_value()}"
                    },
                    json={"query": query, "max_results": 5},
                )
                response.raise_for_status()
        except httpx.HTTPStatusError as error:
            return f"Tavily Search failed (HTTP {error.response.status_code})."
        except httpx.RequestError:
            return "Tavily Search is unavailable."
        return response.json()["results"]

    return tavily_search
