# Skills Documentation Index

Cursor Agent Skills relevant to Assorté development.

## Project Rules

| Resource | Purpose |
|----------|---------|
| [`.cursor/rules/assorti.mdc`](../../.cursor/rules/assorti.mdc) | Architecture and coding rules for all agents |

## AI Development Context

| Document | Purpose |
|----------|---------|
| [`docs/10_AI_Context.md`](../10_AI_Context.md) | AI development rules and context |

## Recommended Skills for Assorté Work

| Skill | When to use |
|-------|-------------|
| Create Cursor Rules | Adding persistent agent guidance |
| Review Bugbot | Code change review before merge |
| Review Security | Security review of auth/AI changes |
| Split to PRs | Breaking large changes into reviewable PRs |

Skills are installed in the user's Cursor skills directory (`~/.cursor/skills-cursor/`).

## Critical Constraints for AI Changes

When modifying AI code, protect:

1. Outfit engine deterministic selection
2. Refinement pattern matching
3. Conversation intent routing

Run P0 regression tests after AI changes (see [`TESTING.md`](../../TESTING.md)).
