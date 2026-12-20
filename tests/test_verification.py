from aether.verification import verify_output


def test_empty_output_fails():
    assert verify_output("question", "")["verdict"] == "failed"


def test_basic_text_passes_structural_checks():
    assert verify_output("question", "A sufficiently long answer.")["verdict"] == "passed_basic_checks"
