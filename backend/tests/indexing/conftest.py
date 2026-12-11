import os

import pytest
from documents.conftest import api as api
from documents.conftest import documents as documents
from tenant.conftest import TenantFixture
from tenant.conftest import anyio_backend as anyio_backend
from tenant.conftest import tenant as tenant


@pytest.fixture
def indexing(documents: TenantFixture) -> TenantFixture:
    if os.getenv("EVIDOC_RUN_INDEX_TESTS") != "1":
        pytest.skip("indexing security requires actual PostgreSQL/private fixture opt-in")
    return documents
