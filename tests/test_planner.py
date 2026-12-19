from aether.planner import classify, decompose
from aether.schemas import TaskKind
def test_arabic_coding_classification():
    assert classify("ابني تطبيق لإدارة المهام") == TaskKind.CODING
def test_multiline_dependencies():
    tasks = decompose("Research the topic\nWrite a summary")
    assert len(tasks) == 2 and tasks[1].depends_on == [tasks[0].id]
