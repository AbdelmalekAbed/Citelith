"""Existing offline cleanup identity handles derived tombstones without text SELECT."""

from uuid import UUID

from sqlalchemy import Connection, text


def recover_runs(connection: Connection, workspace: UUID, version: UUID, deleted: bool) -> int:
    params = {"w": workspace, "v": version}
    if deleted:
        connection.execute(
            text(
                "UPDATE evidoc.source_spans SET status='purged',canonical_text=NULL,"
                "canonical_starts=NULL,byte_starts=NULL,byte_ends=NULL,format_locators=NULL "
                "WHERE workspace_id=:w "
                "AND version_id=:v AND status<>'purged'"
            ),
            params,
        )
        return connection.execute(
            text(
                "UPDATE evidoc.ingestion_runs SET status='purged',"
                "attempt_token=NULL,input_sha=NULL,output_sha=NULL,char_count=NULL,line_count=NULL,"
                "error_code=NULL,finished_at=coalesce(finished_at,statement_timestamp()) "
                "WHERE workspace_id=:w AND version_id=:v AND status<>'purged'"
            ),
            params,
        ).rowcount
    return connection.execute(
        text(
            "UPDATE evidoc.ingestion_runs SET status='failed',"
            "attempt_token=NULL,error_code='interrupted',finished_at=statement_timestamp() "
            "WHERE workspace_id=:w AND version_id=:v AND status='running' "
            "AND started_at<statement_timestamp()-interval '60 seconds'"
        ),
        params,
    ).rowcount
