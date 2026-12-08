# [D-CLAUDE-CONFIG] enforced Claude Code user settings — see docs/decisions.html#D-CLAUDE-CONFIG
# Applied idempotently onto ~/.claude/settings.json by install (apply_jq_deltas);
# only these keys are asserted, so keys Claude Code adds on its own are preserved.
# .env.<KEY> path-assignment auto-vivifies .env and leaves any sibling vars intact.
# Model and effort belong to Claude Code; preserve its defaults and picker choices.
# `skipAutoPermissionPrompt` is absent for the same reason — an upstream migration
# deletes it (→ drift); `skipWorkflowUsageWarning` is the same shape, no migration yet.
# The feedback keys mute Anthropic's draft/survey prompts. /config owns the
# feedbackDrafts row but only rewrites it when the user picks a value, so no drift.
  .skipWorkflowUsageWarning = true
| .attribution = { "commit": "", "pr": "" }
| .env.CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS = "1"
| .teammateMode = "auto"
| .statusLine = { "type": "command", "command": "bash ~/.claude/statusline-command.sh" }
| .feedbackDrafts = "off"
| .feedbackSurveyRate = 0
| .outputStyle = "Plain"
