from aether.schemas import TaskKind, TaskSpec

WORDS = {
 "coding": ["code", "implement", "build", "debug", "برمج", "كود", "ابني"],
 "research": ["research", "بحث", "ابحث", "تحقق من"],
 "math": ["prove", "theorem", "calculate", "proof", "برهان", "مبرهنة", "احسب"],
 "writing": ["write", "draft", "translate", "اكتب", "ترجم"],
 "extraction": ["extract", "parse", "استخرج", "حلل الملف"],
}
def classify(text: str) -> TaskKind:
    for kind, terms in WORDS.items():
        if any(term in text.lower() for term in terms): return TaskKind(kind)
    return TaskKind.GENERAL

def decompose(prompt: str) -> list[TaskSpec]:
    chunks = [line.strip() for line in prompt.splitlines() if line.strip()]
    if len(chunks) < 2:
        kind = classify(prompt)
        return [TaskSpec(id="task-1", description=prompt, kind=kind,
                         min_quality=.7 if kind in (TaskKind.MATH, TaskKind.CODING) else .6)]
    return [TaskSpec(id=f"task-{i+1}", description=chunk, kind=classify(chunk),
                     depends_on=[f"task-{i}"] if i else [])
            for i, chunk in enumerate(chunks)]
