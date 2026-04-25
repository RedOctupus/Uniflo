# Research: P2-10 Remote Skill Install And Dependency Execution Closeout

## Decision: Treat Remote Install Success As Evidence-Gated

**Decision**: `remote_install` is valid only after installation, identity match, dependency readiness, execution verification, and semantic output checks all pass.

**Rationale**: Earlier real validation showed a confirmed candidate can install a different child Skill. Status alone is not enough for downstream P2 flows.

**Alternatives considered**: Accepting registry visibility was rejected because it allows false success. Blocking all remote candidates was rejected because P2-10 must make at least one real remote path usable.

## Decision: Preserve Candidate And Installed Identity Evidence

**Decision**: Acquisition results carry optional evidence for candidate/source_ref/package, installed manifest, parsed identity, selected command, match status, mismatch reason, and verification output summary.

**Rationale**: Failure honesty and validation reports need the same evidence users and maintainers need to distinguish OpenUniflo bugs from provider/package quality issues.

**Alternatives considered**: Only logging evidence was rejected because logs are not part of API/runtime outcomes and must not be required for acceptance.

## Decision: Match SkillsMP Child Skills Conservatively

**Decision**: Rank and validate child Skills by source_ref/package hints, candidate name/description, parsed SKILL metadata, directory/name, command text, manifest capability, and acquisition need terms.

**Rationale**: SkillsMP packages may contain multiple child Skills, and the intended child is not always first. A conservative mismatch is preferable to registering an unrelated capability.

**Alternatives considered**: Using only source_ref basename was rejected because some packages use mismatched directory names. Using only semantic terms was rejected because broad terms such as "data" can overmatch.

## Decision: Keep Dependency Installation Allowlisted And Explicit

**Decision**: Missing allowlisted dependencies enter `dependency_confirmation_required`. Dependencies install only after explicit confirmation; rejection returns structured cancellation/failure.

**Rationale**: Dependency installation changes the user's environment and must not happen from ambiguous replies or remote package instructions.

**Alternatives considered**: Auto-installing dependencies was rejected for safety. Falling back to local create after rejection was rejected because it hides the user's refusal and can create mock success.

## Decision: Expand Verification Rejection Classes

**Decision**: Verification rejects command-not-found, help/usage-only, placeholder, empty/no-result, mock/demo, unrelated semantic output, and clear location mismatches.

**Rationale**: Remote command success can still be unusable or unrelated. The gate must prove user-need relevance, not just process exit status.

**Alternatives considered**: LLM-only semantic judging was rejected for determinism and cost in the automated gate. It may be used later in P2-12 dialog policy, not here.

## Decision: Validate Real Network And Record Provider Drift

**Decision**: Final validation uses `.env` SkillsMP and LLM settings. If no real dependency candidate is found, document search attempts and rely on automated dependency coverage only for that subcase.

**Rationale**: Remote source contents change; P2-10 acceptance depends on honest real validation, not stable provider fixtures.

**Alternatives considered**: Mock-only validation was rejected because it cannot prove the remote first-level path is usable in the live P2 mainline.
