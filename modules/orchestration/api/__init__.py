__all__ = ["app", "workflow_store"]


def __getattr__(name: str):
    if name == "app":
        from modules.orchestration.api.api import app

        return app
    if name == "workflow_store":
        from modules.audit_trace.store import workflow_store

        return workflow_store
    raise AttributeError(name)
