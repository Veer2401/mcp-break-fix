from pathlib import Path

from fastmcp import Client
from pydantic import BaseModel

from mcp_break_fix.toolkit.runner import make_transport

MAX_SOURCE_CHARS = 20_000  # we never send more than this much code to a model


class ParamInfo(BaseModel):
    name: str
    type: str       # "string", "integer", ... as declared in the tool's schema
    required: bool


class ToolInfo(BaseModel):
    name: str
    description: str
    params: list[ParamInfo]


class ServerProfile(BaseModel):
    # Everything the agent is allowed to know about a server.
    server_file: str
    tools: list[ToolInfo]
    source: str            # the server's code (possibly cut off)
    source_truncated: bool


async def inspect_server(server_path: Path) -> ServerProfile:
    # Start the server (through the launcher, so resource limits apply), list its
    # tools, and read its source file.
    server_path = Path(server_path).resolve()

    async with Client(make_transport(server_path)) as client:
        raw_tools = await client.list_tools()

    tools = []
    for t in raw_tools:
        # getattr reads the attribute by name, so the type checker has nothing to
        # complain about, and it also accepts the snake_case spelling.
        schema = getattr(t, "input_schema", None) or getattr(t, "inputSchema", None) or {}
        properties = schema.get("properties", {})
        required = set(schema.get("required", []))
        params = [
            ParamInfo(name=name, type=str(info.get("type", "unknown")), required=name in required)
            for name, info in properties.items()
        ]
        tools.append(ToolInfo(name=t.name, description=t.description or "", params=params))

    text = server_path.read_text()
    return ServerProfile(
        server_file=str(server_path),
        tools=tools,
        source=text[:MAX_SOURCE_CHARS],
        source_truncated=len(text) > MAX_SOURCE_CHARS,
    )