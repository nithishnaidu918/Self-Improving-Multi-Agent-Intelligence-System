"""Client for Evo's stateless JSON-response MCP HTTP transport."""
import json
import os
from urllib.parse import urlsplit

import httpx

from evo.provider import ProviderError

VERSION = "2025-06-18"


def call_http(name, arguments):
    url = os.environ.get("EVO_MCP_URL")
    if not url:
        raise ProviderError("Set EVO_MCP_URL to the Evo MCP HTTP endpoint.")
    headers = {"Accept":"application/json, text/event-stream"}
    try:
        local = urlsplit(url).hostname in {"localhost","127.0.0.1","::1"}
        with httpx.Client(headers=headers,timeout=20,follow_redirects=False,trust_env=not local) as client:
            def request(number, method, params):
                response = client.post(url,json={"jsonrpc":"2.0","id":number,"method":method,"params":params})
                response.raise_for_status()
                body = response.json()
                if body.get("id") != number or "error" in body:
                    raise ProviderError(f"MCP request {method} failed.")
                return body["result"]

            info = request(1,"initialize",{"protocolVersion":VERSION,"capabilities":{},
                                          "clientInfo":{"name":"Evo coordinator","version":"1.0"}})
            if info.get("protocolVersion") != VERSION or "tools" not in info.get("capabilities",{}):
                raise ProviderError("The configured MCP endpoint did not negotiate Evo's tools profile.")
            client.headers["MCP-Protocol-Version"] = VERSION
            initialized = client.post(url,json={"jsonrpc":"2.0","method":"notifications/initialized"})
            initialized.raise_for_status()
            listing = request(2,"tools/list",{})
            if name not in {entry["name"] for entry in listing["tools"]}:
                raise ProviderError(f"The configured MCP server does not advertise {name}.")
            result = request(3,"tools/call",{"name":name,"arguments":arguments})
            if result.get("isError"):
                raise ProviderError(f"MCP tool {name} could not complete its assignment.")
            return json.loads(result["content"][0]["text"])
    except (httpx.HTTPError,ValueError,KeyError,IndexError,TypeError) as exc:
        raise ProviderError(f"Invalid or unavailable MCP HTTP response for {name}.") from exc
