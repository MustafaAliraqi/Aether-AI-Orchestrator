import pytest

from aether.benchmarks import validate_evidence
from aether.schemas import ModelProfile


def test_benchmark_evidence_requires_provenance():
    profile=ModelProfile(id="x",provider="p",model="m",quality={"coding":.8})
    with pytest.raises(ValueError): validate_evidence(profile)


def test_benchmark_evidence_accepts_required_fields():
    profile=ModelProfile(id="x",provider="p",model="m",evidence=[{"source":"url","benchmark":"B","observed_at":"2026-01-01","task":"coding"}])
    validate_evidence(profile)
