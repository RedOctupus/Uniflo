__all__ = ["LLM"]


def __getattr__(name: str):
    if name == "LLM":
        from modules.orchestration.runtime.llm import LLM

        return LLM
    raise AttributeError(name)
