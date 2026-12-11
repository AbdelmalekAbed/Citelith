"""Dedicated acceptance/CI gate: real document cases must exist and cannot skip."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree

EXPECTED_DOCUMENT_TESTS = 80

ESSENTIAL_CASES = {
    "test_asgi_download_disconnect_closes_real_original_even_before_iterator_starts",
    "test_partial_staging_write_failure_cleans_bytes_and_never_commits_metadata",
    "test_authorized_upload_list_detail_original_checksum_and_private_metadata",
    "test_upload_replay_payload_conflict_and_workspace_local_dedup",
    "test_cross_workspace_all_routes_and_version_substitution",
    "test_member_can_read_but_cannot_upload_or_delete",
    "test_logical_delete_immediate_denial_replay_and_no_republication",
    "test_archive_membership_session_revocation_all_new_access_denied",
    "test_untrusted_names_mime_signatures_and_strict_text",
    "test_chunked_oversize_without_content_length_and_multibyte_boundaries",
    "test_actual_partial_disconnect_cleans_stage_and_creates_no_metadata",
    "test_symlink_substitution_and_nonprivate_files_fail_closed",
    "test_storage_budget_and_exclusive_temporary_reservation",
    "test_storage_root_is_bound_to_one_database",
    "test_filesystem_failure_after_receiving_commit_is_inaccessible_and_recoverable",
    "test_database_transaction_rollback_removes_metadata_and_stage",
    "test_crash_after_promotion_before_publish_expires_without_resurrection",
    "test_missing_blob_fails_closed_and_reconciliation_marks_missing",
    "test_tombstone_cleanup_after_actor_revocation_redacts_metadata_and_keeps_unrelated_bytes",
    "test_cleanup_unlink_failure_rolls_back_and_retry_safely_finishes",
    "test_concurrent_delete_same_key_and_active_stream_stops_after_tombstone",
    "test_missing_invalid_or_unscoped_context_returns_no_document_rows",
    "test_cross_workspace_insert_with_check_and_composite_fk_fail",
    "test_runtime_prohibited_direct_access_and_escalation",
    "test_pool_reuse_after_success_failure_and_committed_context_is_empty",
    "test_process_exit_releases_lock_and_leaves_collectable_partial",
    "test_revocation_after_promotion_denies_publication_and_recovery_does_not_publish",
    "test_current_version_composite_fk_rejects_different_document_and_workspace",
    "test_database_failure_after_physical_unlink_can_retry_tombstone_purge",
    "test_immutable_version_trigger_still_denies_accidental_column_grant",
}


def document_results_passed(report: Path) -> bool:
    try:
        cases = ElementTree.parse(report).getroot().findall(".//testcase")
    except (OSError, ElementTree.ParseError):
        return False
    names = {case.get("name", "").split("[", 1)[0] for case in cases}
    return (
        len(cases) == EXPECTED_DOCUMENT_TESTS
        and names >= ESSENTIAL_CASES
        and all(
            case.find(outcome) is None
            for case in cases
            for outcome in ("skipped", "failure", "error")
        )
    )


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="evidoc-document-tests-") as directory:
        report = Path(directory) / "results.xml"
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "backend/tests/documents",
                "-m",
                "document_integration",
                "--tb=short",
                f"--junitxml={report}",
            ],
            env={**os.environ, "EVIDOC_RUN_DOCUMENT_TESTS": "1", "EVIDOC_RUN_TENANT_TESTS": "1"},
            check=False,
        )
        if result.returncode != 0 or not document_results_passed(report):
            print("FAIL: missing, skipped, failed or erroneous document cases block acceptance")
            return 1
    print(
        f"PASS: {EXPECTED_DOCUMENT_TESTS} real PostgreSQL/filesystem document cases; zero skipped"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
