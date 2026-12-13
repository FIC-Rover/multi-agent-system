from contextlib import asynccontextmanager

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools

from core.config import Settings


@asynccontextmanager
async def open_n8n_tools(settings: Settings):
    client = MultiServerMCPClient(
        {
            "n8n": {
                "transport": "stdio",
                "command": "npx",
                "args": ["-y", "n8n-mcp@2.94.2"],
                "env": {
                    "MCP_MODE": "stdio",
                    "LOG_LEVEL": "error",
                    "DISABLE_CONSOLE_OUTPUT": "true",
                    "N8N_API_URL": settings.n8n_api_url,
                    "N8N_API_KEY": settings.n8n_api_key.get_secret_value(),
                    "WEBHOOK_SECURITY_MODE": settings.webhook_security_mode,
                },
            },
        },
    )
    async with client.session("n8n") as session:
        yield await load_mcp_tools(session)
