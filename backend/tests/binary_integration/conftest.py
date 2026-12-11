import os

import pytest
from documents.conftest import api as api
from documents.conftest import documents as documents
from tenant.conftest import TenantFixture
from tenant.conftest import anyio_backend as anyio_backend
from tenant.conftest import tenant as tenant


@pytest.fixture
def binary(documents: TenantFixture) -> TenantFixture:
    if os.getenv("EVIDOC_RUN_BINARY_TESTS") != "1":
        pytest.skip("binary parser integration requires explicit PostgreSQL and storage opt-in")
    return documents
