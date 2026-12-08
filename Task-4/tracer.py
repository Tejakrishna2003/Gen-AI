import json
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class Span:
    trace_id: str
    span_id: str
    parent_span_id: Optional[str]
    name: str
    input: Any
    output: Any = None
    start_time: float = field(default_factory=time.time)
    end_time: Optional[float] = None
    latency_ms: float = 0.0
    tokens: Dict[str, int] = field(default_factory=lambda: {"prompt": 0, "completion": 0, "total": 0})
    cost_usd: float = 0.0
    error: Optional[str] = None
    retries: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def finish(
        self,
        output: Any = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        cost_usd: float = 0.0,
        error: Optional[str] = None,
        retries: int = 0,
    ) -> "Span":
        self.end_time = time.time()
        self.latency_ms = round((self.end_time - self.start_time) * 1000.0, 2)
        self.output = output
        self.tokens = {
            "prompt": prompt_tokens,
            "completion": completion_tokens,
            "total": prompt_tokens + completion_tokens,
        }
        self.cost_usd = round(cost_usd, 6)
        self.error = error
        self.retries = retries
        return self


class Trace:
    """Lightweight observability trace collecting spans for a single pipeline request."""

    def __init__(self, name: str, request_id: Optional[str] = None, metadata: Optional[Dict[str, Any]] = None):
        self.trace_id = f"tr_{uuid.uuid4().hex[:12]}"
        self.name = name
        self.request_id = request_id or self.trace_id
        self.metadata = metadata or {}
        self.spans: List[Span] = []
        self.start_time = time.time()

    def start_span(
        self,
        name: str,
        input_data: Any,
        parent_span_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Span:
        span = Span(
            trace_id=self.trace_id,
            span_id=f"sp_{uuid.uuid4().hex[:10]}",
            parent_span_id=parent_span_id,
            name=name,
            input=input_data,
            metadata=metadata or {},
        )
        self.spans.append(span)
        return span

    def to_dict(self) -> Dict[str, Any]:
        total_latency = round(sum(s.latency_ms for s in self.spans), 2)
        total_tokens = sum(s.tokens["total"] for s in self.spans)
        total_cost = round(sum(s.cost_usd for s in self.spans), 6)
        total_retries = sum(s.retries for s in self.spans)
        errors = [s.error for s in self.spans if s.error]
        return {
            "trace_id": self.trace_id,
            "name": self.name,
            "request_id": self.request_id,
            "metadata": self.metadata,
            "summary": {
                "span_count": len(self.spans),
                "total_latency_ms": total_latency,
                "total_tokens": total_tokens,
                "total_cost_usd": total_cost,
                "total_retries": total_retries,
                "has_error": bool(errors),
                "errors": errors,
            },
            "spans": [asdict(s) for s in self.spans],
        }


def save_traces_jsonl(traces: List[Trace], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for t in traces:
            f.write(json.dumps(t.to_dict()) + "\n")
