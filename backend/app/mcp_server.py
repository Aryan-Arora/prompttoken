"""Local MCP transport for Toksnip's shared prompt services."""

import functools
from typing import Annotated, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from . import services


class ProtectedSpan(BaseModel):
    start: Annotated[int, Field(ge=0, description="Inclusive character offset in the prompt")]
    end: Annotated[int, Field(gt=0, description="Exclusive character offset in the prompt")]


class TokenizerCatalogOutput(BaseModel):
    tokenizers: list[str]
    details: dict[str, dict]


class ProcessingState(BaseModel):
    local: bool
    stored: bool
    forwarded: bool


class AnalysisConsent(BaseModel):
    operation: Literal["analysis_only"]
    prompt_changed: bool
    prompt_forwarded: bool


class AnalysisOutput(BaseModel):
    results: dict[str, dict]
    lint: dict
    processing: ProcessingState
    consent: AnalysisConsent


class ApprovalState(BaseModel):
    status: Literal["preview_only"]
    requires_user_approval: bool
    approved_for_use: bool
    inserted_or_forwarded: bool
    instruction: str


class CompressionPreviewOutput(BaseModel):
    compressed: str
    segments: list[dict] | None = None
    removed: list[str] | None = None
    protected: dict[str, int]
    lost: list[dict]
    tokens: dict[str, dict]
    latency_ms: float
    approval: ApprovalState
    auto: dict | None = None
    warnings: list[dict] = []
    cache: dict | None = None


def _expected_errors(fn):
    """Bad input and missing local files are expected: pass their message to the model instead of
    the SDK's generic "Error executing tool"."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except (services.ServiceInputError, services.ServiceDependencyError) as exc:
            raise ToolError(str(exc)) from exc
    return wrapper


READ_ONLY_LOCAL = ToolAnnotations(
    read_only_hint=True,
    open_world_hint=False,
)

READ_ONLY_PROMPT = ToolAnnotations(
    read_only_hint=True,
    open_world_hint=True,
)

mcp = MCPServer(
    "Toksnip",
    version="0.1.0",
    instructions=(
        "Toksnip analyzes and compresses prompts locally. Analysis and compression "
        "results are previews only. Never replace, paste, forward, submit, or send a "
        "compressed prompt without the user's explicit approval after they see the preview. "
        "Do not describe answer quality as measured for a single prompt."
    ),
)


@mcp.tool(
    title="List Toksnip tokenizers",
    annotations=READ_ONLY_LOCAL,
)
@_expected_errors
def list_tokenizers() -> TokenizerCatalogOutput:
    """List tokenizer IDs available to local Toksnip analysis."""
    return TokenizerCatalogOutput.model_validate(services.tokenizer_catalog())


@mcp.tool(
    title="Analyze a prompt locally",
    annotations=READ_ONLY_PROMPT,
)
@_expected_errors
def analyze_prompt(
    text: Annotated[
        str,
        Field(
            min_length=1,
            description="Prompt text to tokenize and lint locally; it is not stored or forwarded",
        ),
    ],
    tokenizers: Annotated[
        list[str] | None,
        Field(description="Tokenizer IDs; defaults to gpt-4o"),
    ] = None,
) -> AnalysisOutput:
    """Analyze token boundaries and lint findings without changing the prompt."""
    selected = tokenizers or ["gpt-4o"]
    result = services.analyze_prompt(text, selected)
    return AnalysisOutput.model_validate({
        **result,
        "consent": {
            "operation": "analysis_only",
            "prompt_changed": False,
            "prompt_forwarded": False,
        },
    })


@mcp.tool(
    title="Preview prompt compression",
    annotations=READ_ONLY_PROMPT,
)
@_expected_errors
def compress_prompt(
    text: Annotated[
        str,
        Field(
            min_length=1,
            description="Prompt text to compress locally; the output remains a preview",
        ),
    ],
    protected_spans: Annotated[
        list[ProtectedSpan] | None,
        Field(description="Character ranges that must survive exactly as written"),
    ] = None,
    tokenizers: Annotated[
        list[str] | None,
        Field(description="Tokenizer IDs used to report before and after counts"),
    ] = None,
    method: Annotated[
        Literal["rules", "lm", "query", "question_lm", "hybrid", "auto", "logs"],
        Field(description="'auto' picks a method from the prompt, locks rule sentences, and explains why; "
                          "'logs' collapses repeated log lines and keeps every distinct warning and error"),
    ] = "rules",
    level: Literal["light", "medium", "aggressive"] = "medium",
    keep_risky: bool = True,
    query: Annotated[
        str,
        Field(description="Question required by query-conditioned methods"),
    ] = "",
    stable_prefix_chars: Annotated[
        int,
        Field(ge=0, description="Keep this many leading characters exactly, so a provider prompt cache still hits"),
    ] = 0,
    detail: Annotated[
        Literal["summary", "full"],
        Field(description="'summary' (default) returns the compressed text, counts and risks only, which keeps "
                          "the reply short; 'full' also returns the word-by-word comparison"),
    ] = "summary",
) -> CompressionPreviewOutput:
    """Return a compression preview; never inserts, forwards, or applies it."""
    spans = [span.model_dump() for span in (protected_spans or [])]
    for span in spans:
        if span["end"] <= span["start"] or span["end"] > len(text):
            raise services.ServiceInputError(
                f"invalid protected span {span['start']}:{span['end']} for prompt length {len(text)}"
            )

    result = services.compress_prompt(
        text=text,
        protected_spans=spans,
        tokenizer_ids=tokenizers or ["gpt-4o"],
        method=method,
        level=level,
        keep_risky=keep_risky,
        query=query,
        stable_prefix_chars=stable_prefix_chars,
    )
    if detail == "summary":
        # The comparison repeats the whole prompt twice over; in a chat that costs more tokens than
        # compression saves, so it is only sent on request.
        result = {k: v for k, v in result.items() if k not in ("segments", "removed")}
        for item in result["lost"]:
            item.pop("segment", None)
    return CompressionPreviewOutput.model_validate({
        **result,
        "approval": {
            "status": "preview_only",
            "requires_user_approval": True,
            "approved_for_use": False,
            "inserted_or_forwarded": False,
            "instruction": (
                "Show the original, compressed preview, protected-span result, and risk findings. "
                "Ask the user before using the compressed text anywhere."
            ),
        },
    })


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
