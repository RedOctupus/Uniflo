from modules.orchestration.agents.manus import Manus


class UniFlo(Manus):
    """
    Current-structure replacement for the old UniFlo agent.

    The legacy branch exposed a general-purpose `UniFlo` agent as the main
    backend entrypoint. In the refactored repository the evolved implementation
    lives in `Manus`. Keeping this thin alias lets the orchestration layer
    absorb old-branch capabilities without bringing back the old `app/*`
    package layout.
    """

    name: str = "UniFlo"
    description: str = (
        "A versatile agent that can solve various tasks using multiple tools "
        "including MCP-based tools."
    )


__all__ = ["UniFlo"]
