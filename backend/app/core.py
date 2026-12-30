"""Typed tool response and observation shaping primitives."""
from __future__ import annotations
import hashlib, json, re
from dataclasses import dataclass, asdict
from typing import Any, Literal

SENSITIVE = re.compile(
    r"(?i)(api[_-]?key|password|secret|authorization|"
    r"(?:api|access|auth|refresh|bearer|session|model)?[_-]?token$)"
)
ErrorCategory = Literal["transient", "fatal", "user_fixable"]

def redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: ("[REDACTED]" if SENSITIVE.search(str(k)) else redact(v)) for k,v in value.items()}
    if isinstance(value, list): return [redact(v) for v in value]
    return value

def token_count(value: Any) -> int:
    """Offline deterministic estimate: ceil(UTF-8 bytes / 4), at least one for nonempty."""
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return (len(text.encode("utf-8")) + 3)//4

@dataclass
class ToolError:
    code: str
    category: ErrorCategory
    message: str
    retryable: bool = False
    details: dict[str, Any] | None = None

@dataclass
class ToolResponse:
    ok: bool
    data: Any
    error: ToolError | None
    meta: dict[str, Any]
    def as_dict(self) -> dict[str, Any]:
        error=asdict(self.error) if self.error else None
        return {
            "ok":self.ok,
            "data":redact(self.data),
            "error":redact(error),
            "meta":redact(self.meta),
        }

def envelope(data: Any = None, error: ToolError | None = None, **meta: Any) -> dict[str, Any]:
    return ToolResponse(error is None, data, error, meta).as_dict()

def canonical_call(tool: str, args: dict[str, Any], run_id: str) -> tuple[str, str]:
    canonical=json.dumps({"tool":tool,"arguments":args},sort_keys=True,separators=(",",":"),ensure_ascii=False)
    return canonical, hashlib.sha256((run_id+"|"+canonical).encode()).hexdigest()

def shape(raw: Any, budget: int) -> dict[str, Any]:
    if not isinstance(budget, int) or isinstance(budget, bool) or budget < 1:
        raise ValueError("budget must be a positive integer")
    raw=redact(raw); raw_text=json.dumps(raw,ensure_ascii=False,sort_keys=True,separators=(",",":"))
    count=token_count(raw_text); shaped=raw; truncated=False
    summarized=False
    if count > budget:
        truncated=True
        if isinstance(raw,dict):
            # Keep compact scalar fields before falling back to an arbitrary text prefix.
            scalar_fields={key:value for key,value in raw.items() if value is None or isinstance(value,(str,int,float,bool))}
            if scalar_fields and token_count(scalar_fields)<=budget:
                shaped=scalar_fields
                summarized=True
            else:
                shaped=None
        else:
            shaped=None
        if shaped is None:
            char_limit=max(0,budget*4-40); shaped={"truncated":True,"preview":raw_text[:char_limit]}
            while token_count(shaped)>budget and char_limit>0:
                char_limit=max(0,char_limit-8); shaped={"truncated":True,"preview":raw_text[:char_limit]}
            if token_count(shaped)>budget: shaped={}
    return {"content":shaped,"token_count":token_count(shaped),"budget":budget,"truncated":truncated,"summarized":summarized,"tokenizer":"utf8-bytes-div-4-v1","validation":"valid"}
