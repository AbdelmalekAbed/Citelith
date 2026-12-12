"""Offline, digest-pinned bilingual NLI broker and paired-input contract."""

import json
import math
import os
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from evidoc.generation.native import GenerationError, PipeProcess

PROFILE = "mdeberta-mnli-xnli-8adb042-int8"
MAX_PAIRS = 24
MAX_TOKENS = 512
ARTIFACTS = {
    "model_quantized.onnx": (
        338679133,
        "27c39e884c14b03cf46cfc5485971b6db70ff330220d93dfe729c63fde43af0e",
    ),
    "tokenizer.json": (
        16331396,
        "3aca3ce69a0a35aeb144a52c4f1d41c4246b8785f8f398315cc8fb6b24057810",
    ),
}
type Label = Literal["entailment", "neutral", "contradiction"]
type Pair = tuple[str, str]
LABELS: tuple[Label, ...] = ("entailment", "neutral", "contradiction")


@dataclass(frozen=True)
class Score:
    entailment: float
    neutral: float
    contradiction: float
    tokens: int

    @property
    def label(self) -> Label:
        return max(LABELS, key=lambda label: float(getattr(self, label)))


@dataclass(frozen=True)
class Classified:
    scores: list[Score | None]
    peak_rss_kib: int


class ClaimVerifier(Protocol):
    def classify(
        self, pairs: Sequence[Pair], deadline: float, check: Callable[[], None]
    ) -> Classified: ...


class Verifier(PipeProcess):
    def __init__(self, interpreter: Path, root: Path) -> None:
        super().__init__()
        self.interpreter = interpreter.absolute()
        self.root = root.absolute()

    def start(self, deadline: float, check: Callable[[], None]) -> None:
        if self.child is not None:
            return
        try:
            self.child = subprocess.Popen(
                [
                    str(self.interpreter),
                    "-IB",
                    str(Path(__file__).with_name("nli_child.py")),
                    str(self.root),
                    str(os.getpid()),
                ],
                env={"TOKENIZERS_PARALLELISM": "false", "OPENBLAS_NUM_THREADS": "1"},
                cwd="/",
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            assert self.child.stdin is not None and self.child.stdout is not None
            os.set_blocking(self.child.stdin.fileno(), False)
            os.set_blocking(self.child.stdout.fileno(), False)
            if json.loads(self._frame(b"", deadline, check)) != {
                "ready": PROFILE,
                "isolated": True,
            }:
                raise GenerationError("verifier_protocol")
        except (OSError, ValueError, GenerationError):
            self.close()
            raise GenerationError("verifier_unavailable") from None
        except BaseException:
            self.close()
            raise

    def classify(
        self, pairs: Sequence[Pair], deadline: float, check: Callable[[], None]
    ) -> Classified:
        if not 1 <= len(pairs) <= MAX_PAIRS:
            raise GenerationError("verifier_limit")
        self.start(deadline, check)
        try:
            raw = json.loads(
                self._frame(json.dumps(pairs, ensure_ascii=False).encode(), deadline, check)
            )
            scores = [Score(*item) if item is not None else None for item in raw["scores"]]
            rss = raw["peak_rss_kib"]
            if len(scores) != len(pairs) or type(rss) is not int or not 0 < rss <= 2 * 1024**2:
                raise ValueError
            for score in scores:
                if score is None:
                    continue
                values = (score.entailment, score.neutral, score.contradiction)
                if (
                    not all(math.isfinite(x) and 0 <= x <= 1 for x in values)
                    or not math.isclose(sum(values), 1, abs_tol=0.00001)
                    or not 1 <= score.tokens <= MAX_TOKENS
                ):
                    raise ValueError
            return Classified(scores, rss)
        except (ValueError, KeyError, TypeError):
            self.close()
            raise GenerationError("verifier_protocol") from None
        except BaseException:
            self.close()
            raise
