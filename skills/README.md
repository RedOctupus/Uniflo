# Skill Assets

This directory contains project-level Skill assets. Runtime code stays under
`uniflo/`; installable or bundled Skill content is kept here.

## Layout

- `builtin/`: built-in Skills shipped with Uniflo and loaded by default.
- `default/`: optional project-provided default Skills. This stage keeps it as
  an empty boundary.
- `user/`: source-level examples only. Runtime user-created or user-installed
  first-level Skills are stored under the active workspace, usually
  `~/.uniflo/workspace/skills/user`.
- `second_level/`: source-level boundary and documentation only. Runtime
  generated second-level Skills are stored under
  `~/.uniflo/workspace/skills/second_level`.
