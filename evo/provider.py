"""Local model discovery; hosted inference only uses explicit Evo settings."""
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

import httpx

LOCAL = "http://127.0.0.1:11434"
PRIVATE = "http://127.0.0.1:11438"
_start_lock = threading.Lock()


class ProviderError(RuntimeError):
    pass


def local_tags(base=LOCAL, timeout=1.2):
    try:
        with httpx.Client(timeout=timeout, trust_env=False) as client:
            r = client.get(base + "/api/tags")
            r.raise_for_status()
            return [m["name"] for m in r.json()["models"] if m.get("name")]
    except (httpx.HTTPError, KeyError, ValueError, TypeError):
        return []


def installed_models():
    root = Path(os.getenv("OLLAMA_MODELS") or Path.home()/".ollama"/"models") / "manifests/registry.ollama.ai/library"
    return sorted(f"{p.parent.name}:{p.name}" for p in root.glob("*/*") if p.is_file())


def available():
    if os.getenv("EVO_MODEL_URL") and os.getenv("EVO_MODEL_NAME"):
        return os.environ["EVO_MODEL_NAME"]
    models = installed_models() if shutil.which("ollama") else []
    models = models or local_tags()
    return select(models) if models else None


def select(models):
    preferred = os.getenv("EVO_LOCAL_MODEL")
    if preferred:
        return preferred
    text_models = [m for m in models if not any(x in m.lower() for x in ("embed","rerank","bert"))]
    return next((m for m in text_models if m.startswith("qwen2:")), next(iter(text_models), None))


def local_model():
    with _start_lock:
        base = LOCAL
        models = local_tags(base)
        if not models:
            base = PRIVATE
            models = local_tags(base)
        if not models and shutil.which("ollama") and installed_models():
            env = {**os.environ, "OLLAMA_HOST": base.removeprefix("http://"), "OLLAMA_NOPRUNE":"true", "OLLAMA_NO_CLOUD":"true"}
            process = subprocess.Popen([shutil.which("ollama"), "serve"], env=env, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            for _ in range(20):
                time.sleep(.25)
                models = local_tags(base, 3)
                if models or process.poll() is not None:
                    break
        name = select(models)
        if name and name in models:
            return base, name
    raise ProviderError("Open-ended writing needs a running text model. Start Ollama with an installed chat model, "
                        "or set EVO_MODEL_URL and EVO_MODEL_NAME and restart Evo. The meeting prototype and indexed paper search work offline.")


def chat(messages, schema):
    base, name = local_model()
    try:
        with httpx.Client(timeout=httpx.Timeout(240, connect=4), trust_env=False) as client:
            response = client.post(base + "/api/chat", json={"model": name, "stream": False,
                "format": schema.model_json_schema(), "messages": messages,
                "options": {"temperature": 0.2, "num_ctx": 8192, "num_predict": 1600}})
            response.raise_for_status()
            return response.json()["message"]["content"]
    except (KeyError, ValueError, httpx.HTTPError) as exc:
        raise ProviderError(f"The local model {name} could not finish the request ({type(exc).__name__}). Check Ollama and retry.") from exc
