# Provenance and compatibility

`SKILL.md` hands the review to Claude Code's native `/simplify`, run in a T3
subagent on the Claude provider, so every agent gets the same review without a
second copy of the prompt to keep current. Outside T3 it runs `claude -p "/simplify"`
directly; without a signed-in Claude Code it reports that and stops.

Until 2026-12-08 this skill was a word-for-word copy of the Claude Code 2.1.314
prompt, which every non-Claude agent then ran itself. Delegating replaced it, so
there is no copy to diff against new Claude Code releases.

Deployment deliberately omits `~/.claude/skills/simplify`: Claude Code already
has the native command, and a personal skill with the same name can override it.

## Sources

- Claude Code skills documentation: <https://code.claude.com/docs/en/skills>
