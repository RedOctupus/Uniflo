from modules.audit_trace.store.run_store import RunStore
from modules.orchestration.run.engine import RunEngine


def test_service_create_path_returns_contract_run_and_plan(tmp_path):
    engine = RunEngine(RunStore(db_path=tmp_path / "run_plan_service.db"))

    result = engine.create_run_for_task(
        "Create a backend-first MVP",
        session_id="session_1",
        owner_id="default_user",
        source="chat",
        target_type="prompt",
    )

    run = result["run"]
    plan = result["plan"]
    relation_refs = engine.store.list_audit_relation_refs(run.run_id)

    assert run.session_id == "session_1"
    assert run.owner_id == "default_user"
    assert run.source == "chat"
    assert plan.confirmation_required is True
    assert relation_refs
    assert relation_refs[0].to_id == plan.plan_id
