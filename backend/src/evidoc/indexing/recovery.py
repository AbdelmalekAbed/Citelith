"""Offline indexing cleanup uses lifecycle metadata and cannot read lexical payload."""

from uuid import UUID

from sqlalchemy import Connection, text


def recover(connection: Connection, workspace: UUID, version: UUID, deleted: bool) -> int:
    values = {"w": workspace, "v": version}
    if deleted:
        connection.execute(
            text(
                "UPDATE evidoc.chunks SET status='purged',body=NULL,sha256=NULL,"
                "start_offset=NULL,end_offset=NULL WHERE workspace_id=:w AND version_id=:v "
                "AND status<>'purged'"
            ),
            values,
        )
        return connection.execute(
            text(
                "UPDATE evidoc.index_runs SET status='purged',input_sha=NULL,output_sha=NULL,"
                "chunk_count=NULL,attempt_token=NULL,error_code=NULL,"
                "finished_at=coalesce(finished_at,statement_timestamp()) "
                "WHERE workspace_id=:w AND version_id=:v AND status<>'purged'"
            ),
            values,
        ).rowcount
    return connection.execute(
        text(
            "UPDATE evidoc.index_runs SET status='failed',attempt_token=NULL,"
            "error_code='interrupted',"
            "finished_at=statement_timestamp() WHERE workspace_id=:w AND version_id=:v "
            "AND status='running' AND started_at<statement_timestamp()-interval '60 seconds'"
        ),
        values,
    ).rowcount
