"""Conservative model-name matching between providers and benchmark sites.

Two names match only if their identifying tokens are identical (version and size
tokens such as "3.1" and "8" must agree), so "qwen2.5:7b" never matches "qwen2.5 72b".
Reasoning-effort markers are kept apart; several variants matching one model is
reported as ambiguous and callers merge such matches pessimistically.
"""
import re

_TOKEN = re.compile(r"[a-z]+|\d+(?:\.\d+)?")
_QUANT = re.compile(r"[-_:.]?(?:q\d(?:_[a-z0-9]+)*|fp16|bf16|int4|int8)$")
NOISE = {"instruct", "chat", "it", "preview", "latest", "free", "hf", "gguf", "exp", "beta",
         "awq", "gptq", "fp8", "co", "default", "fallback", "text"}
VARIANT = {"reasoning", "thinking", "non", "max", "high", "medium", "low", "minimal", "xhigh"}


def split_name(name: str) -> tuple[frozenset[str], frozenset[str]]:
    """Return (core tokens, variant tokens) for a model name or id."""
    text = _QUANT.sub("", name.lower().strip().split("/")[-1])
    tokens = _TOKEN.findall(text)
    core = frozenset(t for t in tokens if t not in NOISE and t not in VARIANT)
    variant = frozenset(t for t in tokens if t in VARIANT)
    return core, variant


class RecordIndex:
    """Index of benchmark records by alias and by identifying tokens."""

    def __init__(self, records):
        self.by_alias: dict[str, list] = {}
        self.by_core: dict[frozenset[str], list] = {}
        for rec in records:
            exact_only = set(getattr(rec, "exact_aliases", []))
            for alias in {rec.name, *rec.aliases, *exact_only}:
                key = alias.lower().strip()
                if key:
                    self.by_alias.setdefault(key, []).append(rec)
                if alias in exact_only:
                    continue
                core, _ = split_name(alias)
                if core:
                    self.by_core.setdefault(core, []).append(rec)

    def match(self, names: list[str]) -> tuple[list, str]:
        """Return (records, how) where how is 'alias', 'name' or ''."""
        for name in names:
            hits = self.by_alias.get(name.lower().strip(), [])
            if hits:
                return _dedupe(hits), "alias"
        for name in names:
            core, variant = split_name(name)
            hits = self.by_core.get(core, []) if core else []
            if variant:
                hits = [r for r in hits if variant <= split_name(r.name)[1]
                        or any(variant <= split_name(a)[1] for a in (*r.aliases, *r.exact_aliases))]
            if hits:
                return _dedupe(hits), "name"
        return [], ""


def _dedupe(records):
    seen, out = set(), []
    for rec in records:
        if id(rec) not in seen:
            seen.add(id(rec))
            out.append(rec)
    return out
