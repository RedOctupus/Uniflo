SYSTEM_PROMPT = "You are an agent that can execute tool calls"

NEXT_STEP_PROMPT = (
    "If you want to stop interaction, use `terminate` tool/function call.\n"
    "IMPORTANT: The user CANNOT see the outputs of the tools you run. If a tool generates the final result, you MUST include that result in your own message content when you call the `terminate` tool, otherwise the user will see nothing."
)
