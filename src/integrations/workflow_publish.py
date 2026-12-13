import asyncio
import json
import logging
from urllib.parse import quote
from uuid import uuid4

import httpx
from langchain.tools import BaseTool

from core.config import Settings
from integrations.n8n_mcp import open_n8n_tools
from orchestration.workflow import WorkflowDraft, render_workflow

logger = logging.getLogger(__name__)


async def call_tool(tool: BaseTool, args: dict):
    return await tool.ainvoke(
        {"type": "tool_call", "id": uuid4().hex, "name": tool.name, "args": args}
    )


async def publish_workflow(
    settings: Settings, draft: WorkflowDraft, grant: str
) -> tuple[str | None, bool]:
    callback = settings.workflow_callback_url
    if callback is None:
        return None, False
    credential_id = None
    submitted = False
    async with httpx.AsyncClient(
        base_url=f"{settings.n8n_api_url.rstrip('/')}/api/v1/",
        headers={"X-N8N-API-KEY": settings.n8n_api_key.get_secret_value()},
        timeout=12,
    ) as client:
        try:
            async with asyncio.timeout(35):
                credential = {}
                if draft.operations():
                    response = await client.post(
                        "credentials",
                        json={
                            "name": f"Connected workflow {uuid4().hex[:12]}",
                            "type": "httpHeaderAuth",
                            "data": {
                                "name": "X-Workflow-Token",
                                "value": grant,
                                "allowedHttpRequestDomains": "domains",
                                "allowedDomains": callback.host,
                            },
                        },
                    )
                    credential = response.raise_for_status().json()
                    credential_id = credential["id"]
                    credential = {"id": credential_id, "name": credential["name"]}
                workflow = render_workflow(draft, str(callback), credential)
                async with open_n8n_tools(settings) as tools:
                    available = {tool.name: tool for tool in tools}
                    validate = available["validate_workflow"]
                    create = available["n8n_create_workflow"]
                    validation = await call_tool(validate, {"workflow": workflow})
                    if (validation.artifact or {}).get("structured_content", {}).get(
                        "valid"
                    ) is not True:
                        raise ValueError("Invalid workflow")
                    submitted = True
                    result = await call_tool(create, workflow)
                    payload = json.loads(result.content[0]["text"])
                    if payload.get("success") is True and payload["data"].get("id"):
                        return str(payload["data"]["id"]), False
                    if result.status == "success" and payload.get("error") in {
                        "Invalid input",
                        "Workflow validation failed",
                    }:
                        submitted = False
        except Exception as error:  # noqa: BLE001 - MCP transport errors also require cleanup.
            logger.warning(
                "Connected workflow creation failed (%s)", type(error).__name__
            )

        if credential_id and not submitted:
            try:
                response = await client.delete(
                    f"credentials/{quote(str(credential_id), safe='')}"
                )
                response.raise_for_status()
            except httpx.HTTPError:
                logger.warning("Could not clean up an unused n8n credential")
        return None, submitted
