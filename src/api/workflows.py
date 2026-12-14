import asyncio
import hmac
import json
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field, StringConstraints

from agents.n8n.connected import plan_connected_workflow
from core.config import Settings
from integrations.workflow_publish import publish_workflow
from orchestration.graph import build_graph
from orchestration.workflow import WorkflowDraft

router = APIRouter(prefix="/internal/workflows", include_in_schema=False)
logger = logging.getLogger(__name__)


class Account(BaseModel):
    alias: str
    provider: str
    integrationId: str
    accountHint: str


class PlanRequest(BaseModel):
    message: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]
    accounts: list[Account] = Field(max_length=10)


class PublishResponse(BaseModel):
    answer: str
    workflowId: str | None = None
    uncertain: bool = False


def internal_settings(
    request: Request, x_workflow_agent_key: Annotated[str, Header()] = ""
) -> Settings:
    settings = request.app.state.settings
    key = settings.workflow_agent_key
    if key is None or not hmac.compare_digest(
        key.get_secret_value().encode(), x_workflow_agent_key.encode()
    ):
        raise HTTPException(401, "Invalid workflow agent key")
    return settings


@router.post("/plan")
async def plan(
    body: PlanRequest,
    settings: Annotated[Settings, Depends(internal_settings)],
):
    if settings.workflow_callback_url is None:
        return {"answer": "Chưa cấu hình địa chỉ backend cho n8n."}

    try:
        graph = build_graph(settings, {"connected_workflow": plan_connected_workflow})
        async with asyncio.timeout(75):
            result = await graph.ainvoke({"message": body.model_dump_json()})
        return json.loads(result["answer"])
    except Exception as error:  # noqa: BLE001 - Keep provider details out of user responses.
        logger.warning("Workflow planning failed (%s)", type(error).__name__)
        return {
            "answer": "Chưa lập được workflow hợp lệ. Hãy thử mô tả rõ thao tác và tài khoản cần dùng."
        }


@router.post("/publish")
async def publish(
    draft: WorkflowDraft,
    settings: Annotated[Settings, Depends(internal_settings)],
    x_workflow_token: Annotated[str, Header(min_length=73, max_length=73)],
) -> PublishResponse:
    workflow_id, uncertain = await publish_workflow(settings, draft, x_workflow_token)
    if workflow_id:
        return PublishResponse(
            answer=f'Đã tạo workflow "{draft.name}". Workflow chưa kích hoạt.',
            workflowId=workflow_id,
        )
    if uncertain:
        return PublishResponse(
            answer="Chưa xác nhận được kết quả tạo workflow. Hãy kiểm tra n8n trước khi gửi lại.",
            uncertain=True,
        )
    return PublishResponse(
        answer="Chưa tạo được workflow. Hãy kiểm tra cấu hình n8n và quyền tạo credential."
    )
