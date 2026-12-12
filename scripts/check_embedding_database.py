"""Read-only actual restricted-role and embedding catalog audit."""

from contextlib import closing

from evidoc.embeddings.worker import WorkerSettings


def main() -> None:
    with closing(WorkerSettings().connect()) as c:
        assert c.execute(
            "SELECT rolname,rolsuper,rolbypassrls,rolcreatedb,rolcreaterole,"
            "rolreplication,rolinherit"
            " FROM pg_roles WHERE rolname=current_user"
        ).fetchone() == ("evidoc_worker", False, False, False, False, False, False)
        assert c.execute(
            "SELECT count(*) FROM pg_auth_members WHERE member=current_user::regrole"
        ).fetchone() == (0,)
        assert c.execute(
            "SELECT has_database_privilege(current_database(),'TEMP'),"
            "has_database_privilege(current_database(),'CREATE'),"
            "has_schema_privilege('evidoc','CREATE')"
        ).fetchone() == (False, False, False)
        for table in ("embedding_jobs", "embedding_vectors", "embedding_worker_health"):
            assert c.execute(
                "SELECT pg_get_userbyid(relowner),relrowsecurity,relforcerowsecurity "
                "FROM pg_class WHERE oid=to_regclass(%s)",
                ("evidoc." + table,),
            ).fetchone() == ("evidoc_owner", True, True)
            assert c.execute(
                "SELECT has_table_privilege(to_regclass(%s),'SELECT'),"
                "has_table_privilege(to_regclass(%s),'INSERT')",
                ("evidoc." + table, "evidoc." + table),
            ).fetchone() == (False, False)
        rows = c.execute(
            "SELECT p.proname,pg_get_userbyid(p.proowner),p.proconfig,p.prosecdef,"
            "has_function_privilege(p.oid,'EXECUTE'),NOT EXISTS(SELECT 1 FROM "
            "aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) acl "
            "WHERE acl.grantee=0 AND acl.privilege_type='EXECUTE') "
            "FROM pg_proc p JOIN pg_namespace n ON p.pronamespace=n.oid "
            "WHERE n.nspname='evidoc' AND p.proname LIKE 'embedding_%'"
        ).fetchall()
        assert len(rows) == 13
        public_worker_calls = {
            "embedding_claim",
            "embedding_batch",
            "embedding_heartbeat",
            "embedding_finish",
            "embedding_fail",
            "embedding_signal",
        }
        for name, owner, path, definer, access, private in rows:
            assert owner == (
                "evidoc_session_fn" if name == "embedding_session_live" else "evidoc_embedding_fn"
            )
            assert path == ["search_path=pg_catalog, pg_temp"] and private
            assert access == (name in public_worker_calls)
            if access:
                assert definer
    print("PASS: restricted LOGIN, no DDL/table access, FORCE RLS and narrow fixed-path ACLs")


if __name__ == "__main__":
    main()
