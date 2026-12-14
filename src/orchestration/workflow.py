import json
import re
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

NodeType = Literal[
    "connectedApi",
    "selectListField",
    "n8n-nodes-base.manualTrigger",
    "n8n-nodes-base.scheduleTrigger",
    "n8n-nodes-base.set",
    "n8n-nodes-base.if",
    "n8n-nodes-base.switch",
    "n8n-nodes-base.filter",
    "n8n-nodes-base.splitOut",
    "n8n-nodes-base.aggregate",
    "n8n-nodes-base.limit",
    "n8n-nodes-base.sort",
    "n8n-nodes-base.merge",
    "n8n-nodes-base.removeDuplicates",
]
DATA_REF = r'\$(?:json|\("[A-Za-z0-9 _-]+"\)\.(?:first\(\)|item)\.json)(?:\.[A-Za-z_][A-Za-z0-9_]*|\[\d+\])*'


class ApiInputs(BaseModel):
    pathParams: dict[str, Any] = Field(default_factory=dict)
    query: dict[str, Any] = Field(default_factory=dict)
    body: Any = None


class ApiStep(ApiInputs):
    account: str
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"]
    path: str = Field(min_length=1, max_length=500)

    def operation(self) -> dict:
        return self.model_dump(include={"account", "method", "path"})


class ListSelection(BaseModel):
    array: str
    field: str
    output: str

    @field_validator("array", "field", "output")
    @classmethod
    def check_field_name(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
            raise ValueError("Use a simple field name.")
        safe_reference(f"$json.{value}")
        return value


class Node(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    type: NodeType
    typeVersion: float = 1
    parameters: dict[str, Any] = Field(default_factory=dict)

    @field_validator("type", mode="before")
    @classmethod
    def normalize_type(cls, value: str) -> str:
        if isinstance(value, str) and re.fullmatch(
            r"(?:n8n-nodes-base\.)?connectedApi(?:\.[A-Za-z0-9_-]+)*", value
        ):
            return "connectedApi"
        return value


class Edge(BaseModel):
    node: str
    type: Literal["main"] = "main"
    index: int = Field(default=0, ge=0, le=10)


class WorkflowDraft(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    nodes: list[Node] = Field(min_length=1, max_length=20)
    connections: dict[str, dict[Literal["main"], list[list[Edge]]]]

    def operations(self) -> list[dict]:
        return [
            ApiStep.model_validate(node.parameters).operation()
            for node in self.nodes
            if node.type == "connectedApi"
        ]


class WorkflowDraftError(ValueError):
    pass


def safe_reference(value: str) -> str:
    if not re.fullmatch(DATA_REF, value) or re.search(
        r"\.(?:constructor|prototype|__proto__)(?:\.|\[|$)", value
    ):
        raise WorkflowDraftError("Use a simple field reference such as $json.messages.")
    return value


def body_expression(value: Any) -> str:
    if isinstance(value, dict):
        if set(value) == {"$ref"}:
            return safe_reference(value["$ref"])
        return (
            "{ "
            + ",".join(
                f"{body_expression(key)}:{body_expression(item)}"
                for key, item in value.items()
            )
            + " }"
        )
    if isinstance(value, list):
        return "[" + ",".join(map(body_expression, value)) + "]"
    return (
        json.dumps(value, allow_nan=False)
        .replace("{", "\\u007b")
        .replace("}", "\\u007d")
    )


def check_native_parameters(value: Any) -> None:
    if isinstance(value, dict):
        for item in value.values():
            check_native_parameters(item)
    elif isinstance(value, list):
        for item in value:
            check_native_parameters(item)
    elif isinstance(value, str) and (value.startswith("=") or "{{" in value):
        match = re.fullmatch(r"=\{\{\s*(.*?)\s*\}\}", value)
        if not match:
            raise WorkflowDraftError(
                "Use simple n8n expressions such as ={{ $json.messages }}."
            )
        safe_reference(match[1])


def render_workflow(draft: WorkflowDraft, callback: str, credential: dict) -> dict:
    nodes = []
    step_index = 0
    for index, node in enumerate(draft.nodes):
        data = node.model_dump() | {"id": str(uuid4()), "position": [index * 240, 0]}
        if node.type == "connectedApi":
            step = ApiStep.model_validate(node.parameters)
            payload = step.model_dump(include={"pathParams", "query", "body"})
            data.update(
                type="n8n-nodes-base.httpRequest",
                typeVersion=4.2,
                credentials={"httpHeaderAuth": credential},
                parameters={
                    "method": "POST",
                    "url": f"{callback.rstrip('/')}/api/workflows/runtime/{step_index}",
                    "authentication": "genericCredentialType",
                    "genericAuthType": "httpHeaderAuth",
                    "sendBody": True,
                    "specifyBody": "json",
                    "jsonBody": "={{ JSON.stringify("
                    + body_expression(payload)
                    + ") }}",
                    "options": {
                        "redirect": {"redirect": {"followRedirects": False}},
                        "timeout": 60000,
                    },
                },
            )
            step_index += 1
        elif node.type == "selectListField":
            selection = ListSelection.model_validate(node.parameters)
            source = f"$json.{selection.array}"
            data.update(
                type="n8n-nodes-base.set",
                typeVersion=3.4,
                parameters={
                    "mode": "manual",
                    "assignments": {
                        "assignments": [
                            {
                                "id": str(uuid4()),
                                "name": selection.output,
                                "type": "array",
                                "value": "={{ (Array.isArray("
                                + source
                                + ") ? "
                                + source
                                + " : []).map(item => item?."
                                + selection.field
                                + ").filter(value => value != null) }}",
                            }
                        ]
                    },
                    "options": {},
                },
            )
        else:
            check_native_parameters(node.parameters)
        nodes.append(data)
    return {
        "name": draft.name,
        "nodes": nodes,
        "connections": draft.model_dump()["connections"],
        "settings": {
            "executionOrder": "v1",
            "saveDataSuccessExecution": "none",
            "saveDataErrorExecution": "none",
        },
    }
