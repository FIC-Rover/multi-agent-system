import json
import logging
import re

from deepagents import create_deep_agent
from langchain.agents.structured_output import ToolStrategy
from langchain.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_google_genai.chat_models import (
    ChatGoogleGenerativeAIError,
    GoogleAPIError,
)
from pydantic import BaseModel, Field

from core.config import Settings
from integrations.n8n_mcp import open_n8n_tools
from orchestration.workflow import (
    NATIVE_NODES,
    WorkflowDraft,
    WorkflowDraftError,
    render_workflow,
)

logger = logging.getLogger(__name__)

ENDPOINT = re.compile(
    r"^[ \t]*(?:[-*][ \t]+)?`?(GET|POST|PUT|PATCH|DELETE)[ \t]+"
    r"(/[A-Za-z0-9_{}./~:@-]+)`?[ \t]*\r?$",
    re.MULTILINE,
)


class WorkflowPlan(BaseModel):
    answer: str = Field(description="Reply in the user's language")
    draft_json: str = Field(
        default="",
        description="Complete workflow JSON, or empty when no workflow should be created",
    )


async def plan_connected_workflow(message: str, settings: Settings) -> str:
    model = ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        api_key=settings.google_api_key.get_secret_value(),
    )
    accounts = {
        account["alias"]: account["provider"]
        for account in json.loads(message)["accounts"]
    }
    documented: set[tuple[str, str, str]] = set()
    search_error: int | None = None

    @tool
    async def lookup_api(account: str, operation: str) -> str:
        """Find an operation in the provider's official API documentation using Google Search."""
        nonlocal search_error
        if account not in accounts:
            return "Select an account from the supplied aliases."
        if search_error is not None:
            return "Google Search is unavailable for this request."
        try:
            result = await model.ainvoke(
                f"Use Google Search to verify the official {accounts[account]} API for {operation}. "
                "For each confirmed endpoint, write a plain line 'METHOD /version/path/{parameter}' "
                "with no backticks, query string or hostname. Then describe parameters, response, "
                "required scope and source. If not confirmed, omit the endpoint line.",
                tools=[{"google_search": {}}],
            )
        except (ChatGoogleGenerativeAIError, GoogleAPIError) as error:
            search_error = (
                getattr(error, "code", None)
                or getattr(error.__cause__, "code", None)
                or 0
            )
            logger.warning(
                "Google Search lookup failed (%s, HTTP %s)",
                type(error).__name__,
                search_error or "unknown",
            )
            return "Google Search is unavailable for this request."
        grounding = result.response_metadata.get("grounding_metadata") or {}
        if not grounding.get("grounding_chunks"):
            return "No grounded documentation was found."
        endpoints = ENDPOINT.findall(result.text)
        if not endpoints:
            return "No endpoint was found in the required format."
        documented.update((account, method, path) for method, path in endpoints)
        return (
            "Use one of these exact (method, path) pairs: "
            + json.dumps(endpoints)
            + "\nPut placeholder values in pathParams.\n"
            + result.text
        )

    async with open_n8n_tools(settings) as tools:
        agent = create_deep_agent(
            model=model,
            tools=[
                lookup_api,
                *[tool for tool in tools if tool.name in {"search_nodes", "get_node"}],
            ],
            response_format=ToolStrategy(WorkflowPlan),
            system_prompt=(
                "Design n8n workflows. The input is JSON with the user message and server-verified "
                "account aliases. Use only those aliases. For each external API operation verify the "
                "provider's official docs with lookup_api. If docs or account selection are missing, "
                "ask the user and leave draft_json empty. Use get_node for native node parameters. "
                "Only return a draft for explicit workflow creation requests and never claim execution. "
                "Return JSON containing name, nodes and connections in normal n8n format. Nodes need "
                "name, type, typeVersion and parameters. Native node types use n8n-nodes-base.* "
                f"and these short names: {', '.join(sorted(NATIVE_NODES))}. "
                "Call lookup_api before drafting each external operation. Use the exact "
                "node type connectedApi with parameters account, method, path, pathParams, "
                "query and body. Copy the verified method and path verbatim. Put placeholder "
                "values in pathParams. Provider-specific nodes and raw HTTP Request nodes "
                "are unsupported for connected accounts. "
                "For dynamic API inputs use an object "
                'like {"$ref":"$json.id"} instead of an expression string. '
                "For native parameters use simple data references such as ={{ $json.id }}."
            ),
        )
        result = await agent.ainvoke(
            {"messages": [{"role": "user", "content": message}]},
            config={"recursion_limit": 30},
        )

    plan = result["structured_response"]
    if search_error is None or documented:
        if not plan.draft_json:
            return json.dumps({"answer": plan.answer})
        draft = WorkflowDraft.model_validate_json(plan.draft_json)
        operations = draft.operations()
        if all(
            (op["account"], op["method"], op["path"]) in documented for op in operations
        ):
            try:
                render_workflow(draft, str(settings.workflow_callback_url), {})
            except WorkflowDraftError as error:
                logger.warning("Workflow draft rejected: %s", error)
                return json.dumps(
                    {"answer": "Bản nháp chứa node hoặc biểu thức chưa được hỗ trợ."}
                )
            return json.dumps(
                {
                    "answer": plan.answer,
                    "draft": draft.model_dump(),
                    "operations": operations,
                }
            )

    if search_error == 429:
        answer = "Gemini trả lỗi 429 khi tra Google Search. Kiểm tra quota Search Grounding và billing của project."
    elif search_error is not None:
        answer = "Gemini không tra được Google Search. Xem log agent để biết mã lỗi."
    else:
        answer = "Chưa xác minh được tài liệu API của dịch vụ."
    return json.dumps({"answer": answer})
