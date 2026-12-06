"""Single-turn, synchronous A2A 1.0 JSON-RPC adapter for the Evo coordinator."""
import hashlib
import json
import logging
import os
from threading import Lock
from uuid import NAMESPACE_URL, uuid5

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import ValidationError

from evo import rpc
from evo.contracts import Task
from evo.provider import ProviderError
from evo.workflow import run_task

router = APIRouter()
LOCKS = tuple(Lock() for _ in range(64))
MODES = ("text/plain","application/json")
SKILLS = {
    "brief": ("Decision brief","Evaluate a decision using supplied source notes."),
    "papers": ("Paper search","Collect annotated research papers with source links."),
    "meeting": ("Meeting prototype","Return a standalone meeting-room HTML prototype."),
    "answer": ("Written response","Plan, research, draft and critique an open-ended response.")
}


@router.get("/.well-known/agent-card.json")
def card(request: Request):
    base = os.environ.get("EVO_AGENT_BASE_URL") or str(request.base_url)
    return {
        "name":"Evo", "description":"Multi-agent workflow coordinator with evaluation and experience retrieval.",
        "version":"1.0.0", "capabilities":{"streaming":False,"pushNotifications":False},
        "supportedInterfaces":[{"url":base.rstrip("/")+"/api/a2a","protocolBinding":"JSONRPC","protocolVersion":"1.0"}],
        "defaultInputModes":list(MODES), "defaultOutputModes":list(MODES),
        "skills":[{"id":key,"name":name,"description":description,"tags":[key]} for key,(name,description) in SKILLS.items()]
    }


def identifier(value, field):
    if not isinstance(value,str) or not value.strip() or len(value)>256:
        raise rpc.RpcError(-32602,f"{field} must be a nonempty identifier of up to 256 characters")
    return value


def parse_task(message):
    if not isinstance(message,dict) or message.get("role") != "ROLE_USER":
        raise rpc.RpcError(-32602,"Send a message with role ROLE_USER")
    if "taskId" in message:
        raise rpc.RpcError(-32004,"This agent accepts new single-turn tasks")
    parts = message.get("parts")
    if not isinstance(parts,list) or not 1<=len(parts)<=20:
        raise rpc.RpcError(-32602,"Provide one to twenty message parts")
    lines = []
    options = None
    for part in parts:
        if not isinstance(part,dict):
            raise rpc.RpcError(-32602,"Invalid message part")
        keys = set(part).intersection(("text","data","url","raw"))
        if keys=={"text"} and isinstance(part["text"],str):
            lines.append(part["text"])
        elif keys=={"data"} and isinstance(part["data"],dict) and options is None:
            options = dict(part["data"])
        else:
            raise rpc.RpcError(-32005,"Use text parts and at most one JSON object containing Evo task fields")
    fields = options or {}
    if lines:
        if "goal" in fields:
            raise rpc.RpcError(-32602,"Provide the goal in text or data only once")
        fields["goal"] = "\n".join(lines)
    return Task.model_validate(fields)


def render(run, modes=MODES):
    delegation = run["delegation"]
    payload = run["artifact"] or run["report"]
    if run["output"]=="meeting":
        text = payload["html"]
    elif run["output"]=="papers":
        text = "\n".join([run["report"]["recommendation"],payload["origin"],
                          *(f"{p['title']} ({p['year']}) — {p['url']}" for p in payload["papers"])])
    elif run["output"]=="answer":
        text = payload["answer"]
    else:
        text = "\n\n".join([run["report"]["recommendation"],
                            *(f["quote"] for f in run["report"]["findings"]),
                            *(run["report"][k] for k in ("experiment","decision_rule","risk") if run["report"][k])])
    parts = []
    if "text/plain" in modes:
        parts.append({"text":text,"mediaType":"text/plain"})
    if "application/json" in modes:
        parts.append({"data":payload,"mediaType":"application/json"})
    return {"id":run["id"],"contextId":delegation["context_id"],
            "status":{"state":"TASK_STATE_COMPLETED"},
            "metadata":{"evoOutcome":run["status"],"score":run["score"],"attempts":len(run["attempts"])},
            "artifacts":[{"artifactId":run["id"]+"-output","name":run["output"],"parts":parts}]}


def submit(store, params):
    message = params.get("message")
    task = parse_task(message)
    msg_id = identifier(message.get("messageId"),"messageId")
    task_id = uuid5(NAMESPACE_URL,"urn:evo:a2a:message:"+msg_id)
    context_id = identifier(message.get("contextId",str(task_id)),"contextId")
    config = params.get("configuration",{})
    if not isinstance(config,dict):
        raise rpc.RpcError(-32602,"configuration must be an object")
    if config.get("returnImmediately") or config.get("pushNotificationConfig"):
        raise rpc.RpcError(-32004,"Only synchronous task submission is available")
    modes = config.get("acceptedOutputModes") or list(MODES)
    if not isinstance(modes,list) or not all(isinstance(v,str) for v in modes):
        raise rpc.RpcError(-32602,"acceptedOutputModes must be an array of media types")
    selected = [v for v in MODES if v in modes or "*/*" in modes]
    if not selected:
        raise rpc.RpcError(-32005,"Supported response modes are text/plain and application/json")
    canonical = json.dumps([context_id,task.model_dump()],sort_keys=True,ensure_ascii=False)
    fingerprint = hashlib.sha256(canonical.encode()).hexdigest()
    delegation = {"task_id":str(task_id),"context_id":context_id,"message_id":msg_id,"fingerprint":fingerprint}
    with LOCKS[task_id.int % len(LOCKS)]:
        try:
            run = store.get(str(task_id))
        except KeyError:
            run = run_task(task,store,delegation=delegation)
        if run.get("delegation",{}).get("fingerprint") != fingerprint:
            raise rpc.RpcError(-32602,"messageId was already used with a different task or context")
    return {"task":render(run,selected)}


@router.post("/api/a2a")
async def receive(request: Request):
    request_id = None
    try:
        if request.headers.get("content-type","").split(";")[0].strip() not in {"application/json","application/a2a+json"}:
            return rpc.error(None,-32600,"JSON content type required",415)
        body = await rpc.envelope(request)
        request_id = body.get("id")
        if request_id is None:
            raise rpc.RpcError(-32600,"A request ID is required")
        if request.headers.get("a2a-version","1.0") != "1.0":
            raise rpc.RpcError(-32009,"Supported A2A version is 1.0")
        params = body.get("params",{})
        if not isinstance(params,dict):
            raise rpc.RpcError(-32602,"Expected object params")
        if params.get("tenant"):
            raise rpc.RpcError(-32602,"This agent card declares a single-user interface without a tenant")
        store = request.app.state.store
        if body["method"]=="SendMessage":
            output = await run_in_threadpool(submit,store,params)
        elif body["method"]=="GetTask":
            task_id = identifier(params.get("id"),"id")
            try:
                run = await run_in_threadpool(store.get,task_id)
            except KeyError:
                raise rpc.RpcError(-32001,"Task not found")
            if not run.get("delegation"):
                raise rpc.RpcError(-32001,"Task not found")
            output = render(run)
        elif body["method"] in {"SendStreamingMessage","CancelTask","SubscribeToTask"}:
            raise rpc.RpcError(-32004,"This endpoint supports synchronous SendMessage and GetTask")
        else:
            raise rpc.RpcError(-32601,"Method not found")
        return rpc.result(request_id,output)
    except rpc.RpcError as exc:
        return rpc.error(request_id,exc.code,str(exc))
    except ValidationError as exc:
        return rpc.error(request_id,-32602,str(exc.errors(include_input=False,include_url=False)))
    except ProviderError as exc:
        return rpc.error(request_id,-32603,str(exc))
    except Exception:
        logging.getLogger(__name__).exception("A2A workflow failed")
        return rpc.error(request_id,-32603,"Internal workflow error")
