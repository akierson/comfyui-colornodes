# Coding standards

## Comments

- Default to no comment. Rename, extract or type the code until it reads on its own; a surprise in our own code is fixed in the code, not explained.
- A comment is allowed only for: behaviour forced by an external dependency, platform or protocol we cannot reshape; a public API contract; a license header; an issue or RFC link for a constraint code cannot express; an ADR pointer where the code looks wrong without the decision. When the right refactor is too large, a one-line why is allowed and a follow-up is filed.
- Docstrings follow the same rule: drop ones that restate the name or signature.
- Never cite a plan file, narrate history or phases, use banner dividers (`# -----`, `# ── Section ──`) or leave commented-out code.
- `noqa`, `eslint-disable`, `@ts-ignore` and `@ts-expect-error` carry a reason. If the rule catches real bugs, fix the code instead.
- A comment citing an ADR must not cite a superseded one.
- Clean up on touch: when a diff touches a file, remove the comments in it that no longer qualify.
