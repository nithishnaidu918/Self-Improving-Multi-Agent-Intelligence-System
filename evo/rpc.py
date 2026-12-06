"""JSON-RPC envelope handling shared by the local protocol endpoints."""
from fastapi.responses import JSONResponse


class RpcError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def error(request_id, code, message, status=200):
    return JSONResponse({"jsonrpc":"2.0","id":request_id,"error":{"code":code,"message":message}},status_code=status)


async def envelope(request):
    try:
        body = await request.json()
    except (ValueError, UnicodeError):
        raise RpcError(-32700,"Parse error")
    if not isinstance(body,dict) or body.get("jsonrpc") != "2.0" or not isinstance(body.get("method"),str):
        raise RpcError(-32600,"Invalid JSON-RPC request")
    if "id" in body and type(body["id"]) not in (str,int):
        raise RpcError(-32600,"Request ID must be a string or integer")
    return body


def result(request_id, value):
    return {"jsonrpc":"2.0","id":request_id,"result":value}
