# Research: P2-6D Natural-Language Provider And Renderer Closeout

## Decision: Use Optional LLM With Deterministic Safety Fallback

**Rationale**: P2-6B already established an LLM-assisted classifier with schema validation and deterministic fallback. P2-6D should apply the same pattern to dialog intent, parameter extraction, and rendering so the main path improves when a real LLM is available but remains testable and safe without one.

**Alternatives considered**:

- Hardcoded phrases only: rejected because P2-6B follow-up explicitly identifies it as insufficient.
- LLM-only decisions: rejected because high-risk actions must be safe under missing credentials, malformed output, or model failure.

## Decision: Dialog Intent Is Pending-State Scoped

**Rationale**: The same text can mean different things in different states. `没问题，开始吧` should confirm execution only during parameter confirmation, while a question during remote/dependency confirmation must not install anything.

**Alternatives considered**:

- Global confirmation/rejection helpers: rejected because they cause brittle and unsafe transitions.
- Separate bespoke parser for every state: rejected because a shared schema keeps behavior auditable and testable.

## Decision: Parameter Extraction Uses Original Request Plus Current Reply

**Rationale**: Candidate confirmation replies often contain no business value. Extraction must use the original user need, selected candidate input contract, capability summary, existing collected values, and current reply while filtering dialog-only text.

**Alternatives considered**:

- Current concatenation of original input and reply: rejected because it can append `用第一个` or `确认执行` into `query`.
- Asking for every required input again: rejected because it regresses natural-language usability.

## Decision: Weather Fallback Uses Real Provider By Default

**Rationale**: Existing weather connector supports `open_meteo` and `http_open_meteo`. Creation fallback should default to that provider for weather/forecast and return structured failure if provider validation fails. Mock remains a development-only explicit option.

**Alternatives considered**:

- Keep mock fallback for reliability: rejected because real validation must not claim mock success.
- Disable fallback entirely for weather: rejected because a real local Open-Meteo skill can be valid and useful.

## Decision: Candidate Presentation Carries Provider And Risk Metadata

**Rationale**: Users need to know whether a candidate is personal, local, auto-composed, remote, local factory, real provider, unknown provider, or mock/demo. This also supports testable mock demotion and validation evidence.

**Alternatives considered**:

- Put metadata only in API metadata: rejected because candidate content must be user-visible enough for chat usage.
- Infer provider from display name only: rejected because manifests and first-level refs are more reliable.

## Decision: Renderer Is Orchestration-Level For This Slice

**Rationale**: A formal first-level renderer skill is a documented follow-up, but P2-6D needs immediate user-facing summaries in `/api/chat`. An orchestration helper can render weather and generic DataResult outputs while retaining raw execution evidence in metadata.

**Alternatives considered**:

- Build formal renderer skill now: rejected as beyond the slice boundary.
- Continue returning JSON summaries only: rejected because it fails the main usability goal.
