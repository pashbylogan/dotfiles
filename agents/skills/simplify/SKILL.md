---
name: simplify
description: Review the changed code for reuse, simplification, efficiency, and altitude cleanups, then apply the fixes, by running Claude Code's native /simplify in a T3 subagent. Quality only — it does not hunt for bugs. Use when the user asks for /simplify or to clean up recent changes; accepts an optional PR, branch, or file path target.
---

Claude Code's built-in `/simplify` does this review. Run it there instead of
reproducing it here.

1. Inside T3 Code, launch one subagent with `delegate_task` on the Claude
   provider (`target.providerInstanceId` is `claudeAgent`; confirm the ID and
   pick the model with `orchestrator_capabilities` and the `t3-subagents`
   skill). It must run in this checkout, not a separate worktree, so its fixes
   land in the working tree under review. Its whole task is:
   `/simplify <target or focus, if the user gave one>`.
2. When it finishes, read `git diff` for what it changed and relay its summary
   of what was fixed and what was skipped. Don't redo the review yourself.
3. Without T3's `delegate_task`, or when the Claude provider is unavailable,
   run Claude Code directly from the checkout root instead:
   `claude -p --permission-mode acceptEdits --allowedTools "Bash(git *)" "/simplify <target or focus>"`.
   Then do step 2. If `claude` isn't installed or signed in, say so and stop.
   Don't fall back to reviewing it yourself.
