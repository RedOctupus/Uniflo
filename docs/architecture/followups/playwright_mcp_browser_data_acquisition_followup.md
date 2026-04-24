# Playwright MCP Browser Data Acquisition Follow-up

## Background

P2-2 has established the first-level skill retrieval and acquisition closure for
local search, remote search, confirmed install, and controlled local creation.
During the P2-2 acceptance review, browser-operated data acquisition emerged as
a separate follow-up need.

For platforms such as Xiaohongshu and Douyin, direct public API access is often
unavailable, incomplete, or unstable. A user-facing acquisition flow therefore
needs a controlled way to operate a browser, reuse user-authorized sessions, and
extract data from rendered pages.

OpenUniflo already contains browser-related building blocks:

1. `BrowserUseTool` under the orchestration runtime.
2. `XhsMediaCrawlerTool` under data ingest.
3. MCP client/server infrastructure and `config/mcp.json`.

This follow-up records Playwright MCP as a candidate browser operation layer for
future data acquisition work. It does not expand P2-2 into second-level skill
assembly, marketplace, scheduler, memory, recommendation, or automated
orchestration.

## Problem Statement

The current P2-2 skill acquisition contract can install or create first-level
skills, but it does not yet define a production browser execution substrate for
platform data acquisition.

Browser-based data acquisition needs more than a SKILL.md file:

1. Browser runtime availability and dependency checks.
2. Login/session ownership and storage boundaries.
3. Human-in-the-loop handling for login, CAPTCHA, and risk prompts.
4. Per-platform rate limits and failure/fraud-risk states.
5. Structured extraction into OpenUniflo data schemas.
6. Audit records showing what browser capability was used and why.

Without this layer, browser-oriented skills such as `agent-browser` can be
retrieved and installed as documents, but OpenUniflo cannot safely assume they
are immediately executable or suitable for frequent access to protected
platforms.

## Candidate Direction: Playwright MCP

Playwright MCP can provide browser automation to an MCP-capable runtime through
standard MCP tools backed by Playwright.

Expected strengths:

1. It is based on the Playwright ecosystem, which is mature and widely used for
   browser automation and testing.
2. It supports structured accessibility snapshots for model-driven interaction.
3. It has explicit browser selection options such as Chrome, Firefox, WebKit,
   and Microsoft Edge.
4. It can support persistent or isolated profile modes depending on runtime
   configuration.
5. It fits OpenUniflo's existing MCP connection model better than treating all
   browser automation as plain shell commands.

Expected limitations:

1. It does not remove platform risk. Xiaohongshu and Douyin can still rate-limit,
   challenge, or block accounts.
2. It still needs user-owned login/session handling.
3. It does not by itself define platform-specific extraction schemas.
4. Cloud browser, proxy, CAPTCHA, and LLM costs remain external operational
   costs if those services are used.
5. OpenUniflo still needs adapter code to map MCP browser interactions into
   data-ingest outputs.

## Current OpenUniflo MCP Support

OpenUniflo currently has MCP support, but Playwright MCP is not configured by
default.

Relevant files:

1. [apps/mcp_server/main.py](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/apps/mcp_server/main.py)
2. [apps/mcp_cli/main.py](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/apps/mcp_cli/main.py)
3. [modules/orchestration/runtime/tools/mcp.py](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/orchestration/runtime/tools/mcp.py)
4. [modules/orchestration/runtime/mcp/server.py](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/orchestration/runtime/mcp/server.py)
5. [config/mcp.json](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/config/mcp.json)

The current `config/mcp.json` contains no configured servers:

```json
{
  "mcpServers": {}
}
```

A future Playwright MCP experiment would add a stdio MCP server entry, for
example:

```json
{
  "mcpServers": {
    "playwright": {
      "type": "stdio",
      "command": "npx",
      "args": ["@playwright/mcp@latest", "--browser=chrome"]
    }
  }
}
```

The exact browser, profile mode, storage state, user data directory, and network
policy must be decided in the implementation slice.

## Browser Data Acquisition Use Cases

Initial use cases should remain first-level and platform-specific:

1. Search Xiaohongshu content from a user-provided keyword.
2. Read a Xiaohongshu note detail page from a user-provided URL.
3. Search Douyin content from a user-provided keyword.
4. Read a Douyin video or profile page from a user-provided URL.
5. Extract visible page text, title, author, interaction counts, media URLs when
   permitted by the user's access rights and platform behavior.

These should produce data-ingest outputs, not multi-skill plans.

## Risk And Governance Requirements

Browser automation against protected consumer platforms must be treated as
risk-sensitive.

Future implementation must include:

1. **User authorization**
   Use only user-owned or user-authorized sessions. Do not use shared account
   pools.

2. **Human-in-the-loop login and verification**
   Login, QR-code scan, SMS verification, CAPTCHA, and risk prompts must pause
   execution and request user action. The system must not attempt to bypass
   verification challenges.

3. **Rate limits and quotas**
   Enforce per-user, per-platform, and per-session limits. Avoid unbounded
   scrolling, bulk keyword sweeps, or high-frequency repeated requests.

4. **Risk-state outputs**
   Browser data acquisition should return bounded states such as
   `requires_user_login`, `requires_user_verification`, `rate_limited`,
   `blocked_by_platform_risk`, and `unsupported_without_authorization`.

5. **Session isolation**
   Keep user sessions isolated. Do not reuse cookies, profiles, or storage state
   across users.

6. **Auditability**
   Record which browser provider was used, which platform was accessed, whether
   user confirmation was required, and why execution stopped.

7. **No evasion feature**
   Do not implement CAPTCHA bypass, account-pool rotation, stealth claims, or
   platform restriction circumvention as product features.

## Relationship To Existing Browser Options

### BrowserUseTool

`BrowserUseTool` is already present in OpenUniflo and can be the fastest local
MVP path. It is useful for browser navigation, clicking, input, scrolling, and
content extraction inside the current Python runtime.

However, it is currently more Chromium/Chrome-oriented in configuration and is
not an MCP server.

### agent-browser

`agent-browser` is an AI-friendly CLI skill for browser operation. It is useful
for command-line workflows and installable skill discovery.

However, installing a SKILL.md that depends on `agent-browser` does not
guarantee the CLI, Chrome, session state, or required dependencies are present.
OpenUniflo should treat such skills as requiring dependency eligibility checks
before execution.

### Playwright MCP

Playwright MCP is a stronger candidate for a long-term browser operation layer
because it can be connected through the existing MCP client model and has a
clear browser automation substrate.

It should be evaluated as a runtime provider, not merely as a retrieved
first-level skill.

## Recommended Follow-up Direction

Suggested implementation sequence:

1. **Add a Playwright MCP connection spike**
   Configure a local Playwright MCP server in `config/mcp.json` and prove
   OpenUniflo can list and call its tools.

2. **Define browser acquisition result states**
   Add bounded states for login, verification, platform risk, rate limit, and
   unsupported access.

3. **Create a narrow Xiaohongshu browser acquisition prototype**
   Start with user-provided URL or keyword, low frequency, and user-owned
   session. Return structured DataResult-compatible output.

4. **Compare against XhsMediaCrawlerTool**
   Use the dedicated crawler where it is more stable; use Playwright MCP as
   fallback or human-in-the-loop browser operation layer.

5. **Extend to Douyin only after Xiaohongshu stabilizes**
   Do not implement both platforms at full depth in the same first slice.

6. **Add dependency and policy gates**
   Verify Node, Playwright MCP availability, browser installation, session
   configuration, and user authorization before execution.

## Suggested Acceptance Criteria For Future Slice

A future slice that implements this follow-up should satisfy:

1. Playwright MCP can be configured and connected through OpenUniflo's existing
   MCP client infrastructure.
2. A browser data acquisition request can operate a page with user-visible
   confirmation and bounded failure states.
3. Xiaohongshu URL or keyword acquisition returns structured, bounded data
   without bypassing login or verification.
4. Risk states are explicit and test-covered.
5. Session/cookie storage is user-isolated and never shared across users.
6. The implementation has tests for MCP connection failure, browser dependency
   failure, login-required, verification-required, rate-limited, and successful
   extraction paths.
7. The implementation does not enter second-level skill assembly, scheduler,
   memory, recommendation, or automated learning.

## Non-goals For Current Work

This follow-up does not implement:

1. Playwright MCP installation or runtime wiring.
2. Xiaohongshu or Douyin production scraping.
3. CAPTCHA bypass or anti-platform restriction evasion.
4. Account pools or shared platform credentials.
5. Second-level skill assembly or automated browser planning.
6. Market publishing, scheduler, memory, recommendation, or learning.

## Status

- Functional status: documented follow-up only
- Architecture status: recommended for browser data acquisition slice
- Priority: medium-high for Xiaohongshu/Douyin data acquisition
- Scope owner: post-P2 browser data acquisition / MCP runtime integration
