# Contract: Second-level Skill Minimum Assembly / Execution

## Public Python API

```python
async def assemble_second_level_skill(
    request: SecondLevelSkillAssemblyRequest | dict[str, Any],
) -> SecondLevelSkillAssemblyResult | SecondLevelSkillFailure
```

Creates and persists a local executable second-level skill definition.

```python
def load_second_level_skill(second_level_skill_id: str) -> SecondLevelSkillDefinition
```

Loads a local second-level definition by id.

```python
async def execute_second_level_skill(
    request: SecondLevelSkillExecutionRequest | dict[str, Any],
) -> SecondLevelSkillExecutionResult | SecondLevelSkillFailure
```

Executes a second-level skill by invoking its referenced first-level skills in declaration order.

## Runtime Tools

### `second_level_skill_assemble`

Required:

- `name`
- `description`
- `user_goal`

Optional:

- `intent`
- `first_level_skill_ids`
- `acquisition_result`
- `acquisition_results`
- `execution_policy`
- `input_contract`
- `output_contract`
- `created_by`
- `source_run_id`

Returns the shared assembly result/failure shape.

### `second_level_skill_execute`

Required:

- `second_level_skill_id`
- `inputs`

Optional:

- `user_id`
- `source_run_id`

Returns the shared execution result/failure shape.

## Boundary Guarantees

- The assembly tool does not search second-level skills.
- The assembly tool does not call Market or remote sources.
- The service rejects any ref count that does not match the explicit execution policy.
- The execution tool does not split tasks, auto-select skills, infer dependencies, or auto-compose pipelines.
- Failures are bounded and do not expose raw tracebacks, secrets, provider payloads, or unrestricted paths.
