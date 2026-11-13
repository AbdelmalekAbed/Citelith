"""Safe runtime check; no credentials or exception bodies are printed."""

from evidoc.core.config import get_settings
from evidoc.persistence.database import create_database_engine, database_ready

engine = create_database_engine(get_settings())
try:
    if not database_ready(engine):
        raise SystemExit("FAIL: restricted runtime or migration readiness check failed")
    print("PASS: restricted runtime identity and migrated database are ready")
finally:
    engine.dispose()
