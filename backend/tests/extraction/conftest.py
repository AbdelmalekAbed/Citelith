import os

import pytest
from documents.conftest import api as api
from documents.conftest import documents as documents
from tenant.conftest import TenantFixture
from tenant.conftest import anyio_backend as anyio_backend
from tenant.conftest import tenant as tenant


@pytest.fixture
def extraction(documents: TenantFixture) -> TenantFixture:
    if os.getenv("EVIDOC_RUN_EXTRACTION_TESTS") != "1":
        pytest.skip("extraction requires explicit real PostgreSQL/private-file integration opt-in")
    return documents
