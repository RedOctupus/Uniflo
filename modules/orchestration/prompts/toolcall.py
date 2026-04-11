SYSTEM_PROMPT = "You are an agent that can execute tool calls"

NEXT_STEP_PROMPT = (
    "If you want to stop interaction, use `terminate` tool/function call.\n"
    "IMPORTANT: The user CANNOT see the outputs of the tools you run. If a tool generates the final result, or you have reached a final conclusion, you MUST include that result in the `final_answer` argument when you call the `terminate` tool, otherwise the user will see nothing. `final_answer` is the formal and only way to display the final result to the user."
)
