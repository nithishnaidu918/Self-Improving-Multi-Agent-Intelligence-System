"""Stateless MCP Streamable HTTP endpoint, JSON-response mode."""
import asyncio
import json
from urllib.parse import urlsplit

from fastapi import APIRouter, Request, Response
from pydantic import ValidationError

from evo import rpc, toolkit
from evo.mcp_client import VERSION

router = APIRouter()


@router.post("/api/mcp")
async def exchange(request: Request):
    if request.headers.get("content-type","").split(";")[0].strip() != "application/json":
        return rpc.error(None,-32600,"JSON content type required",415)
    origin = request.headers.get("origin")
    if origin:
        try:
            parsed = urlsplit(origin)
            local_origin = parsed.scheme in {"http","https"} and parsed.hostname in {"localhost","127.0.0.1","::1"}
        except ValueError:
            local_origin = False
        if not local_origin:
            return Response(status_code=403)
    request_id = None
    try:
        body = await rpc.envelope(request)
        request_id = body.get("id")
        method = body["method"]
        params = body.get("params",{})
        if not isinstance(params,dict):
            raise rpc.RpcError(-32602,"Expected object params")
        if request.headers.get("mcp-protocol-version",VERSION) != VERSION and method != "initialize":
            return rpc.error(request_id,-32600,"Unsupported MCP version",400)
        if request_id is None:
            if not method.startswith("notifications/"):
                raise rpc.RpcError(-32600,"Request ID required")
            return Response(status_code=202)
        if method == "initialize":
            if not isinstance(params.get("protocolVersion"),str) or not isinstance(params.get("clientInfo"),dict) or not isinstance(params.get("capabilities"),dict):
                raise rpc.RpcError(-32602,"Expected clientInfo, capabilities and protocolVersion")
            output = {"protocolVersion":VERSION,"capabilities":{"tools":{}},
                      "serverInfo":{"name":"Evo evidence","version":"1.0"}}
        elif method == "ping":
            output = {}
        elif method == "tools/list":
            output = {"tools":toolkit.catalog()}
        elif method == "tools/call":
            name = params.get("name")
            if not isinstance(name,str) or name not in toolkit.TOOLS:
                raise rpc.RpcError(-32602,"Unknown Evo tool")
            try:
                # A workflow can call this server while occupying a FastAPI worker.
                # Use the event loop's executor so concurrent workflows cannot exhaust the tool workers.
                data = await asyncio.to_thread(toolkit.call,name,params.get("arguments",{}))
                output = {"content":[{"type":"text","text":json.dumps(data,ensure_ascii=False)}],"isError":False}
            except ValidationError as exc:
                output = {"isError":True,"content":[{"type":"text","text":str(exc.errors(include_input=False,include_url=False))}]}
        else:
            raise rpc.RpcError(-32601,"Method not found")
        return rpc.result(request_id,output)
    except rpc.RpcError as exc:
        return rpc.error(request_id,exc.code,str(exc))
