__all__ = [
    "create_sandbox",
    "delete_sandbox",
    "get_session_execute_request_cls",
    "get_or_start_sandbox",
    "start_supervisord_session",
]


def __getattr__(name: str):
    if name in {
        "create_sandbox",
        "delete_sandbox",
        "get_session_execute_request_cls",
        "get_or_start_sandbox",
        "start_supervisord_session",
    }:
        from modules.orchestration.runtime.daytona.sandbox import (
            create_sandbox,
            delete_sandbox,
            get_session_execute_request_cls,
            get_or_start_sandbox,
            start_supervisord_session,
        )

        return {
            "create_sandbox": create_sandbox,
            "delete_sandbox": delete_sandbox,
            "get_session_execute_request_cls": get_session_execute_request_cls,
            "get_or_start_sandbox": get_or_start_sandbox,
            "start_supervisord_session": start_supervisord_session,
        }[name]
    raise AttributeError(name)
