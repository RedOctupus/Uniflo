# Research: First-level Skill Retrieval And Acquisition

## Decision: Put acquisition policy in a new service coordinator

**Rationale**: Existing source classes provide primitive search/install/eligibility operations. They should not own cross-source ordering, fallback, or explanation. A dedicated service keeps P2-2 behavior testable and prevents policy drift into runtime tools.

**Alternatives considered**: Extending `SkillSourceManager` directly was rejected because it currently only registers and retrieves sources. Embedding the chain in a runtime tool was rejected because the service must also be available through `modules.data_ingest.public_api`.

## Decision: Local source is always first

**Rationale**: The required P2-2 order starts with local first-level skills. Local hit must short-circuit to avoid unnecessary remote calls and duplicate creation.

**Alternatives considered**: Parallel local/remote search was rejected because it violates the required explanation order and can install remotely despite a local match.

## Decision: Default remote order is SkillsMP then SkillHub; GitHub is explicit only

**Rationale**: SkillsMP and SkillHub already expose keyword search. GitHub's current source explicitly reports keyword search unsupported, so GitHub can only be deterministic when the caller provides a source URL.

**Alternatives considered**: Trying GitHub keyword search was rejected because it would require a new search implementation outside P2-2 scope.

## Decision: Remote install success requires local runnable verification

**Rationale**: Installed remote content must become a local first-level skill that the registry can load. Local eligibility is the repository's existing runnable fact source.

**Alternatives considered**: Trusting remote install result alone was rejected because install result does not prove `LocalSkillLibrary.load_bundle()` can execute later.

## Decision: Deterministic fake remote validation is mandatory

**Rationale**: Required validation must not depend on external credentials or network. Fake remote sources can exercise the same service branch and local install verification path in temporary directories.

**Alternatives considered**: Live-only SkillsMP/SkillHub validation was rejected because missing credentials would make acceptance nondeterministic.
