# Central coding-agent configuration

Dotfiles owns portable instructions/skills, harness-specific configuration sources,
and the companion-tool recipe. It does **not** own credentials, sessions,
conversation history, caches or downloaded runtime packages. [D-AGENT-SKILLS]

The `hill-climb` skill designs eval-driven iteration loops; its `SKILL.md` and
`references/` are preserved unchanged from the user-supplied `hill-climb.skill`
archive. It deploys to all four managed skill roots below. [D-AGENT-SKILLS]

## Layout and ownership

- `instructions/AGENTS.md`: shared user-wide guidance. This is separate from the
  repository-root `AGENTS.md`, which describes working on dotfiles. It originated
  from the existing Pi user guidance. Its `T3 Code only` section keeps ephemeral
  scratch in `/tmp` and favors direct work, targeted evidence, actionable messages,
  scoped locks and risk-sized review; these defaults do not apply outside T3.
  T3 runtime routing lives in the `t3-subagents` skill, which the shared file
  points to, so non-T3 sessions don't carry it. Shared instructions remain
  authoritative about whether to delegate or retry, handoffs and verification;
  the skill only selects the runtime/model once delegation is chosen. Stable
  selection rules live in its `SKILL.md`; replaceable defaults and the candidate
  promotion/rollback checklist live in `references/model-routing.md`. `references/free-models.md`
  records free-endpoint privacy eligibility, not model quality. T3 still owns
  capability discovery, launches, permissions, isolation and child lifecycle.
- `harnesses/claude/`: Claude settings delta and static statusline Stow package.
- `harnesses/pi/`: Pi settings/web/Sol-pi deltas and static PDF-extension Stow package. [D-PI-WEB]
- `harnesses/opencode/`: OpenCode settings delta (not a Stow package).
- Codex: `./install` prepends `project_doc_fallback_filenames = ["CLAUDE.md"]` to
  `~/.codex/config.toml` so Codex reads repos that only ship a CLAUDE.md.
- `skills/`: local workflow skills and the upstream URL for `ub-mode`.
- `tools/`: floating upstream dependencies and disposable-project CLI tests.

Static scripts/extensions use **per-file Stow links** from `harnesses/`, with
`--no-folding`. Mutable agent settings keep their narrow jq merges in the main
Omarchy installer; Pi's deltas are handled by the existing portable agent-config script. Neither mechanism owns whole agent directories. No auth,
MCP credentials, machine endpoints, model-catalog state or session files are
copied into dotfiles. Shared instructions and skills are **real managed copies**,
so they remain readable without this checkout; harness instruction files are
links to the one instruction copy.

## Install and verify

From the repository root:

```sh
make agents                 # shared instructions + static assets + skills + tools + Pi overlay
make verify-agents          # read-only/offline verification of that portable subset
```

The main `./install` and `make verify` include the same operations on Omarchy.
Headless/non-Omarchy hosts use the standalone targets; they do not run unrelated
Omarchy setup or merge desktop-specific settings. Requirements: Linux, Python
3.11+, GNU Stow, uv, Git and network access for initial tool installation. The Pi
step additionally requires an existing Pi launcher, Git, jq, and Node.js

> =22.19/npm on PATH; it never installs a system runtime. Pi configuration is included in
> `make agent-config` / `make verify-agent-config`, not a separate command.
> `PI_CODING_AGENT_DIR` selects an alternative Pi
> root; `PI_BIN` optionally selects its launcher. Individual `agent-config`, `verify-agent-config`, `agent-skills`,
> and `verify-agent-skills` targets remain available.

Pi's web tools are Omarchy's own Pi package. Omarchy hosts link it themselves;
hosts without Omarchy get the same `~/.pi/agent/extensions/omarchy` link to a
shallow sparse checkout of the newest stable Omarchy release tag. A desktop
upgrade needs no dotfiles version bump. Pi's native CLI tracks Sol-pi's upstream
default branch.
The agent-config script merges the settings and Sol-pi JSON deltas. It does not
alter Pi itself. Action Fusion,
local ObservationPack, and native Online Context Compact are on;
Evidence-Preserving Reducer is off to prevent separate model calls containing
diagnostic logs. Local observation
archives persist with session storage. Trusted project `sol-pi.json` overrides
replace the user-wide profile; review them before trust. [D-PI-WEB]

Shared instructions deploy as one copy at `~/.agents/AGENTS.md`, Omarchy 4.6's
shared rules file. Pi's `~/.pi/agent/AGENTS.md`, Codex's `~/.codex/AGENTS.md`,
Claude's `~/.claude/CLAUDE.md`, OpenCode's `~/.config/opencode/AGENTS.md` and
Antigravity's `~/.gemini/AGENTS.md` are symlinks to it — the layout
`omarchy agent instructions` creates, and headless hosts get the same layout.
The one difference is Antigravity: Omarchy links `~/.gemini/config/AGENTS.md`,
but T3 Code runs `agy` from a private profile that mirrors only
`~/.gemini/AGENTS.md`. Standalone `agy` reads either, so the repo uses the
top-level path only; if Omarchy recreates its link, `agy` loads the shared
file once. Edit
`instructions/AGENTS.md` here, not the deployed copy. Existing differing
instructions stop installation; review and save them before explicitly resolving
the conflict. [D-AGENT-SKILLS]

Skills deploy to:

- `~/.agents/skills/`: the shared native location for Pi and Codex.
- `~/.claude/skills/`: compatibility copies, except `simplify` (keep Claude's native command).
- `~/.config/opencode/skills/`: compatibility copies pending positive discovery
  evidence for the installed OpenCode version. Latest docs advertise the shared
  root, but the installed v2.1.4 skill API returned no skills during the probe.
  Do not remove this compatibility path based on docs alone.
- `~/.gemini/config/skills/`: Antigravity copies, beside Omarchy's own skill
  links there. Standalone `agy` 1.5.16+ also reads `~/.agents/skills/`, but T3
  Code runs it with `GEMINI_HOME` set to a private profile that mirrors only
  this folder, so the shared root never reaches T3's Antigravity sessions.

Codex's native shared-root discovery was verified through its local app-server
`skills/list` API, which reported both the shared copies and the old Codex-specific
copies. The latter were archived and removed to avoid duplicate selectors.
No provider/model call was used for discovery. Claude and Pi source references
stay untouched by the skill-copy deployment.

Restart agent sessions, or `/reload` in Pi. Ask for the skill by name; Pi supports
`/skill:ub-mode`, `/skill:ub-tools`, `/skill:t3-subagents`, `/skill:cleanup` and
`/skill:simplify` (with optional target/focus).

## Conflicts and drift

Edit canonical sources here, not deployed copies. State manifests under
`~/.local/state/dotfiles/` record installed instruction/skill hashes. Local edits,
unknown same-name resources, added files and symlinks cause a preflight failure;
unrelated resources remain untouched. Identical existing content can be adopted.
Save conflicts outside discovery paths before resolving them. Static Stow files
follow Stow's ordinary conflict rules; never use automatic `--adopt`.

Copies refresh on `make agents` or `make update`. There is no background
sync or automatic pruning of removed source skills. Deployed resources update one at a
time with incremental ownership records, not as a global transaction. Re-run an
interrupted install without concurrently editing its destinations.

The isolated tool environment lives at `~/.local/share/unclebob-tools/.venv/`,
with a recipe receipt beside it. `~/.local/bin/{crapper,dryer,mutator}` link to
that environment, not to the checkout. Mutator's otherwise undeclared crapper
runtime dependency is explicit. Installation runs real CLI smoke tests; offline
verification checks deployed copies, ownership, links and the recipe receipt,
not every installed package byte.

## Update channels

- `ub-mode` tracks its upstream default branch and keeps the upstream license
  with the installed copy. Local skills, including `ub-tools` usage notes, still
  come from this checkout. `uml-viewer` is optional and not installed.
- crapper, dryer, and mutator track their default branches. uv resolves the
  newest compatible dependencies in scratch; no lockfile is committed. The
  language pack stays on its latest compatible 1.x release until the tools move
  to the 2.x API. A failed candidate smoke test does not replace the live runtime.
- Run `make agents` to refresh on demand. Avoid concurrent CLI runs while the
  live environment is being synced. Restoring a repo revision does not by itself
  restore external packages that now follow upstream.

## Verification and migration

CI covers managed-copy behavior, Stow orchestration, instruction conflicts,
state preservation, upstream selection and mocked update failures without
network access. CLI smoke tests exercise CRAP/duplication snapshots and real
bounded mutation testing on temporary projects, preserving original source.
The static harness package was additionally exercised with real Stow in a
throwaway home and on this host.

The initial pinned upstream tests passed 144 crapper, 80 dryer and 76 mutator
tests; two additional crapper tests need optional missing Babashka/zsh-UML
prerequisites. This is not evidence for every project's language runtime.

Previous standalone source/history, initial guidance and obsolete managed Codex
copies are preserved in timestamped directories under
`~/.local/state/dotfiles/migrations/`. Only known, unchanged managed content was
retired; no unrelated skills or agent state were removed. Unknown links and real
conflicting files require explicit resolution.

To uninstall, first preserve edits, unstow only `claude` from
`agents/harnesses`, and remove only the deployed files/directories recorded by
the two ownership manifests and the three runtime CLI links. Never remove whole
agent directories, their credentials, or unrelated state.
