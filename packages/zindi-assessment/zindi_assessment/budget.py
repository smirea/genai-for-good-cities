# SPDX-License-Identifier: Apache-2.0
"""Verified <=3B Apache-2.0 model registry and pre-inference budget gateway for Zindi."""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

_THINK_BLOCK_RE = re.compile(r"<think>([\s\S]*?)</think>", re.IGNORECASE)


def strip_thinking_blocks(text: str) -> tuple[str, str]:
    """Strip `<think>...</think>` blocks from model output, returning `(clean_answer, extracted_thinking)`."""
    thoughts: list[str] = []

    def _collect(match: re.Match[str]) -> str:
        thoughts.append(match.group(1).strip())
        return ""

    cleaned = _THINK_BLOCK_RE.sub(_collect, text).strip()
    # Also strip any unclosed leading `<think>` block if generation hit max_new_tokens mid-thought.
    if "<think>" in cleaned.lower():
        idx = cleaned.lower().find("<think>")
        thoughts.append(cleaned[idx + len("<think>") :].strip())
        cleaned = cleaned[:idx].strip()
    return cleaned, "\n".join(t for t in thoughts if t)


@dataclass(frozen=True)
class ModelSpec:
    model_id: str
    total_parameters: int
    license_spdx: str
    supports_vision: bool
    supports_thinking: bool
    recommended_role: str


APPROVED_ZINDI_MODELS: dict[str, ModelSpec] = {
    "Qwen/Qwen3-1.7B": ModelSpec(
        model_id="Qwen/Qwen3-1.7B",
        total_parameters=2_031_739_904,
        license_spdx="Apache-2.0",
        supports_vision=False,
        supports_thinking=True,
        recommended_role="default_text_baseline",
    ),
    "ibm-granite/granite-3.3-2b-instruct": ModelSpec(
        model_id="ibm-granite/granite-3.3-2b-instruct",
        total_parameters=2_533_539_840,
        license_spdx="Apache-2.0",
        supports_vision=False,
        supports_thinking=True,
        recommended_role="pre_run_alternative",
    ),
    "Qwen/Qwen3.5-2B": ModelSpec(
        model_id="Qwen/Qwen3.5-2B",
        total_parameters=2_274_069_824,
        license_spdx="Apache-2.0",
        supports_vision=True,
        supports_thinking=True,
        recommended_role="opt_in_multimodal_candidate",
    ),
}

MAX_PARAMS = 3_000_000_000
MAX_CALLS_PER_QUESTION = 15
MAX_GENERATED_TOKENS_PER_QUESTION = 12_000


class BudgetExceededError(RuntimeError):
    """Raised before any model call that would exceed Zindi's 15-call or 12,000-token limit."""


class ModelPolicyError(ValueError):
    """Raised when attempting to register a disallowed or >3B model, or switch models mid-run."""


@dataclass
class QuestionLedger:
    question_id: str
    calls_used: int = 0
    tokens_generated: int = 0
    call_log: list[dict[str, int | str]] = field(default_factory=list)


@dataclass(frozen=True)
class RawModelOutput:
    text: str
    generated_token_count: int | None
    thinking_token_count: int = 0


class GenerationGateway:
    """Single mandatory chokepoint for ALL generative calls in a Zindi run.

    Enforces:
    1. Strictly ONE approved <=3B Apache-2.0 model frozen for the entire run.
    2. Pre-inference reservation of 1 call and up to `max_new_tokens` BEFORE invoking the model.
    3. Post-inference reconciliation against raw generated tokens (including thinking tokens),
       charging the full reservation when token usage is unknown.
    """

    def __init__(
        self,
        model_id: str = "Qwen/Qwen3-1.7B",
        *,
        max_calls: int = MAX_CALLS_PER_QUESTION,
        max_generated_tokens: int = MAX_GENERATED_TOKENS_PER_QUESTION,
        seed: int = 42,
    ) -> None:
        if model_id not in APPROVED_ZINDI_MODELS:
            raise ModelPolicyError(
                f"Model '{model_id}' is not in APPROVED_ZINDI_MODELS ({sorted(APPROVED_ZINDI_MODELS)})."
            )
        spec = APPROVED_ZINDI_MODELS[model_id]
        if spec.total_parameters > MAX_PARAMS:
            raise ModelPolicyError(
                f"Model '{model_id}' has {spec.total_parameters:,} params (> {MAX_PARAMS:,} Zindi limit)."
            )
        if spec.license_spdx != "Apache-2.0":
            raise ModelPolicyError(f"Model '{model_id}' license '{spec.license_spdx}' is not Apache-2.0.")

        if max_calls <= 0 or max_calls > MAX_CALLS_PER_QUESTION:
            raise ModelPolicyError(
                f"max_calls={max_calls} violates Zindi policy (must be 1..{MAX_CALLS_PER_QUESTION})."
            )
        if max_generated_tokens <= 0 or max_generated_tokens > MAX_GENERATED_TOKENS_PER_QUESTION:
            raise ModelPolicyError(
                f"max_generated_tokens={max_generated_tokens} violates Zindi policy (must be 1..{MAX_GENERATED_TOKENS_PER_QUESTION})."
            )
        self.spec = spec
        self.max_calls = max_calls
        self.max_generated_tokens = max_generated_tokens
        self.seed = seed
        self._ledgers: dict[str, QuestionLedger] = {}

    def ledger(self, question_id: str) -> QuestionLedger:
        if question_id not in self._ledgers:
            self._ledgers[question_id] = QuestionLedger(question_id=question_id)
        return self._ledgers[question_id]

    def remaining_tokens(self, question_id: str) -> int:
        led = self.ledger(question_id)
        return max(0, self.max_generated_tokens - led.tokens_generated)

    def remaining_calls(self, question_id: str) -> int:
        led = self.ledger(question_id)
        return max(0, self.max_calls - led.calls_used)

    def record_restored_usage(self, question_id: str, *, calls_used: int, tokens_generated: int) -> None:
        if calls_used < 0 or calls_used > self.max_calls:
            raise BudgetExceededError(
                f"[{question_id}] Checkpoint calls_used={calls_used} exceeds limit {self.max_calls}."
            )
        if tokens_generated < 0 or tokens_generated > self.max_generated_tokens:
            raise BudgetExceededError(
                f"[{question_id}] Checkpoint tokens_generated={tokens_generated} exceeds limit {self.max_generated_tokens}."
            )
        led = self.ledger(question_id)
        led.calls_used = calls_used
        led.tokens_generated = tokens_generated

    def generate(
        self,
        *,
        question_id: str,
        prompt: str,
        max_new_tokens: int,
        invoke_fn: Callable[[str, int, int], RawModelOutput],
        purpose: str = "answer",
        enable_thinking: bool = False,
    ) -> str:
        if max_new_tokens <= 0:
            raise ValueError("max_new_tokens must be positive")
        led = self.ledger(question_id)

        if led.calls_used + 1 > self.max_calls:
            raise BudgetExceededError(
                f"[{question_id}] Call limit exceeded: {led.calls_used}/{self.max_calls} calls used."
            )
        remaining = self.max_generated_tokens - led.tokens_generated
        if remaining <= 0:
            raise BudgetExceededError(
                f"[{question_id}] Token limit exhausted: {led.tokens_generated}/{self.max_generated_tokens}."
            )

        # Clamp reservation to remaining allowance BEFORE inference.
        reserved = min(max_new_tokens, remaining)
        led.calls_used += 1
        led.tokens_generated += reserved

        try:
            out = invoke_fn(prompt, reserved, self.seed)
        except Exception:
            # Even failed calls keep the conservative call & token reservation.
            led.call_log.append(
                {"purpose": purpose, "reserved": reserved, "actual": reserved, "status": "error"}
            )
            raise

        if out.generated_token_count is None:
            actual = reserved
        else:
            actual = max(0, int(out.generated_token_count) + max(0, int(out.thinking_token_count)))
            if actual > reserved:
                # Reconcile upward and hard-fail if backend overran cap.
                led.tokens_generated += actual - reserved
                if led.tokens_generated > self.max_generated_tokens:
                    raise BudgetExceededError(
                        f"[{question_id}] Backend overran token budget: {led.tokens_generated}/{self.max_generated_tokens}."
                    )
            else:
                led.tokens_generated -= reserved - actual

        led.call_log.append(
            {
                "purpose": purpose,
                "reserved": reserved,
                "actual": actual,
                "thinking": int(out.thinking_token_count),
                "thinking_enabled": int(enable_thinking),
                "status": "ok",
            }
        )
        return out.text

    def summary(self) -> dict[str, object]:
        return {
            "model_id": self.spec.model_id,
            "total_parameters": self.spec.total_parameters,
            "license_spdx": self.spec.license_spdx,
            "seed": self.seed,
            "max_calls": self.max_calls,
            "max_generated_tokens": self.max_generated_tokens,
            "questions_processed": len(self._ledgers),
            "max_calls_observed": max((led.calls_used for led in self._ledgers.values()), default=0),
            "max_tokens_observed": max((led.tokens_generated for led in self._ledgers.values()), default=0),
        }
