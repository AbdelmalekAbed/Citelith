"""Configuration security boundaries; real files/database are covered separately."""

from pathlib import Path

import pytest
from evidoc.core.config import Settings
from pydantic import SecretStr, ValidationError


@pytest.mark.parametrize(
    "directory", ["frontend/public", "backend", "frontend/../.secrets", "frontend/src"]
)
def test_document_storage_cannot_overlap_public_source_or_secret_paths(directory: str) -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            db_password=SecretStr("isolated-test-value-" * 3),
            document_storage_root=Path.cwd() / directory,
        )
