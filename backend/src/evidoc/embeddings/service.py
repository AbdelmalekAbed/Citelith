"""Workspace-scoped job status and durable user intents."""

from typing import Literal
from uuid import UUID

from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import DBAPIError

from evidoc.auth.context import Actor
from evidoc.documents.service import require_writer, select_document
from evidoc.indexing.chunking import IndexFailure
from evidoc.indexing.profile import CONFIG
from evidoc.workspaces.context import tenant_transaction

Action = Literal["status", "enqueue", "retry", "cancel"]


def operate(
    engine: Engine,
    actor: Actor,
    workspace: UUID,
    document: UUID,
    version: UUID,
    action: Action = "status",
    key: UUID | None = None,
) -> dict[str, object]:
    with tenant_transaction(engine, actor, workspace) as c:
        if action != "status":
            require_writer(c, workspace)
        source = select_document(c, workspace, document)
        if source.version_id != version or source.status != "stored":
            raise IndexFailure(404)
        parameters = {"w": workspace, "d": document, "v": version}
        index = c.execute(
            text(
                "SELECT id FROM evidoc.index_runs WHERE workspace_id=:w AND document_id=:d "
                "AND version_id=:v AND status='succeeded' AND config_sha=:config"
            ),
            {**parameters, "config": CONFIG},
        ).scalar_one_or_none()
        if index is None:
            raise IndexFailure(409, "index_required")
        try:
            if action == "cancel":
                c.execute(
                    text("SELECT evidoc.embedding_cancel(:w,:d,:v,:i)"),
                    {**parameters, "i": index},
                )
            elif action in {"enqueue", "retry"}:
                c.execute(
                    text("SELECT evidoc.embedding_request(:w,:d,:v,:i,:key,:retry)"),
                    {**parameters, "i": index, "key": key, "retry": action == "retry"},
                )
        except DBAPIError as exc:
            code = getattr(exc.orig, "sqlstate", None)
            if code in {"42501", "P0002"}:
                raise IndexFailure(404) from None
            if code == "23505":
                raise IndexFailure(409, "job_conflict") from None
            if code == "54000":
                raise IndexFailure(429, "queue_capacity") from None
            if code in {"57014", "55P03"}:
                raise IndexFailure(503, "queue_busy") from None
            raise
        return _status(c, workspace, document, version, index)


def _status(c: Connection, w: UUID, d: UUID, v: UUID, index: UUID) -> dict[str, object]:
    row = (
        c.execute(
            text(
                "SELECT id,profile,status,attempt,total_chunks,completed_chunks,"
                "representation_count,"
                "error_code FROM evidoc.embedding_jobs WHERE workspace_id=:w AND index_id=:i"
            ),
            {"w": w, "i": index},
        )
        .mappings()
        .first()
    )
    health = c.execute(
        text(
            "SELECT state FROM evidoc.embedding_worker_health "
            "WHERE checked_at>statement_timestamp()-interval '45 seconds'"
        )
    ).scalar_one_or_none()
    return {
        "workspace_id": w,
        "document_id": d,
        "version_id": v,
        "index_id": index,
        "worker": health or "stopped",
        **(dict(row) if row else {"status": "not_requested", "attempt": 0}),
    }
