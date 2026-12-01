"""
Stage 25 tests: Solidity compiler (py-solc-x / solcx) dependency and error handling.

Covers: dependency declared, solcx importable, explicit solc version, clear error on
version mismatch, and clear error when the compiler is missing/fails. No network,
no deploy, no broadcast.
"""

import os

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import pytest

from backend.blockchain import deploy_prepare as dp
from deploy_sepolia import SOLC_VERSION

REQ = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "backend", "requirements.txt")


def test_requirements_declares_py_solc_x():
    text = open(REQ, encoding="utf-8").read()
    assert "py-solc-x" in text


def test_solcx_importable():
    pytest.importorskip("solcx")


def test_explicit_solc_version():
    assert SOLC_VERSION == "0.8.24"
    assert dp.EXPECTED_SOLC_VERSION == "0.8.24"


def test_version_mismatch_raises_clear_error(monkeypatch):
    monkeypatch.setattr(dp, "SOLC_VERSION", "0.8.99")
    with pytest.raises(dp.DeployPrepareError, match="unexpected solc version"):
        dp._compile()


def test_missing_compiler_raises_clear_error(monkeypatch):
    def boom():
        raise ImportError("No module named 'solcx'")

    monkeypatch.setattr(dp, "compile_contract", boom)
    with pytest.raises(dp.DeployPrepareError, match="solidity compiler unavailable"):
        dp._compile()


def test_build_artifact_surfaces_compiler_error(monkeypatch):
    monkeypatch.setattr(dp, "compile_contract", lambda: (_ for _ in ()).throw(RuntimeError("download failed")))
    with pytest.raises(dp.DeployPrepareError, match="solidity compiler unavailable"):
        dp.build_deploy_artifact(env={})


def test_build_artifact_works_when_compiler_present():
    pytest.importorskip("solcx")
    artifact = dp.build_deploy_artifact(env={})
    assert artifact["deployment_data"].startswith("0x")
    assert artifact["bytecode_length"] > 0
    assert artifact["broadcast"] is False