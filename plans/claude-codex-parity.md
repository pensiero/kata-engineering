# Claude and Codex compatibility

## Goal

Either assistant can open an existing project, follow its instructions, use
its skills and continue its work. Codex should be usable throughout Kata,
including from the apps. Maintain each shared instruction, skill and script
in one place. Keep only the integration code each assistant requires.

The owner chose Claude's paths as canonical. `AGENTS.md` is a symlink to
`CLAUDE.md`, and Codex skill entries link to Claude's. Claude remains the
first choice in the UI. Implement shared setup, project migration and
interactive launch choices now (steps 1, 2 and 4). Steps 3 and 5, and the
scheduled-run migration, are deferred.

## Progress

- Shared global instructions and custom skills migrated. A fresh Codex
  registry listed all 11 shared personal skills with zero errors.
- All 25 active project instruction locations now use the Claude-first
  symlink convention. Codex also discovered all 20 project skills, including
  the two migrated commands, with zero errors. The 22 versioned project
  migrations are committed locally. Three instruction locations are private,
  ignored or unversioned, so their links are local.
- Interactive launch choices are implemented in both Kata apps, including
  manual schedule runs that open Terminal. Both apps were restarted; browser
  smoke tests checked the displayed order and provider sent by the buttons,
  with backend tests checking the generated commands and permission-sensitive
  scheduled runs. Kata Apps (140 tests), Kata Tracker (61 tests), and the
  Kata Engineering budgets and tracker tests (94 tests) passed.

## Findings (2026-12-18)

- All five Kata skills and the infrastructure skill have working symlinks in
  both assistants' global skill directories. A fresh Codex app-server
  `skills/list` query returned all six enabled, including `tracker`, with zero
  discovery errors in both the workspace and Kata Tracker's project directory.
  A temporary tracker was created, checked, rendered and read through the
  symlink, including the session-start hook output.
- Claude uses `/tracker`; Codex CLI uses `$tracker` or its `/skills` picker.
  Current Codex documentation recommends `~/.agents/skills` for personal
  skills and `.agents/skills` for repository skills. Kata currently links
  into the older `~/.codex/skills` directory. Codex CLI 0.179.0 also omits skill
  descriptions by default, which may affect automatic selection. The reported
  invocation failure has not been reproduced.
- Of 25 instruction-bearing directories in active projects, 16 have only
  `CLAUDE.md`, seven have both instruction files and two have only `AGENTS.md`.
  Two shared pairs are duplicate files. One instruction import has a stale
  path. Codex has no configured project-instruction fallback filename.
- Of 18 Claude project skills, four have a Codex link and 14 lack Codex
  exposure. Two old-style project slash commands need skill equivalents.
  A local skill shares a name with the global Kata `research` skill.
- Claude has additional synced skills, plugins, project memory and two broken
  global agent links. Some synced skills belong to separate workspaces.
  Codex has its own document, spreadsheet, presentation and browser tools.
- Kata Tracker launches `claude` for work, kickoff, conversion and schedules.
  Kata Apps also launches Claude for projects, commits and deployment handoffs.
  Its skill inventory checks files and names, which can miss runtime discovery
  failures and conflicting definitions.

## Migration

### 1. Shared setup and runtime discovery

- Make `kata-init` idempotently link the skill sources into Claude's
  `~/.claude/skills`; entries in Codex's `~/.agents/skills` link to them. Migrate old
  Kata-owned links and detect collisions, broken targets and accidental
  duplicate names. Retain the existing source directories and resources.
- Keep `KATA.md` and the private `OWNER.md` as the sources of global guidance.
  Refresh the marked block in `~/.claude/CLAUDE.md` from the two sources.
  `~/.codex/AGENTS.md` links to this file. Keep model and tool guidance usable
  in both assistants.
- Test skill discovery through Codex's local skill registry and Claude's skill
  picker in fresh sessions. Exercise explicit invocation in both and automatic
  selection for a normal tracker request. Confirm the session-start hook
  produces context for a fixture tracker and is silent elsewhere. Review hook
  trust in Codex and evaluate the CLI skill-description setting if needed.

### 2. Migrate project instructions and skills

- Use `CLAUDE.md` as the canonical project and nested-directory instructions.
  Merge existing instructions and link `AGENTS.md` to the canonical file.
  Resolve imported paths needed by Codex and conflicting instructions.
- Put project skills in `.claude/skills` and expose the same directories to
  Codex via `.agents/skills` links. Move complete skill directories, including
  scripts, references and assets. Convert old slash commands to skills. Audit
  Claude-specific tool names, argument variables, environment paths and skill
  precedence; update existing consumers of moved paths.
- Handle active projects first, preserving working changes and committing each
  project independently. Memory review is deferred to step 3.

### 3. Cover remaining workflows (deferred)

- Inventory synced skills by workspace and workflow. For document, spreadsheet,
  presentation and browser tasks, check whether Codex's existing capabilities
  fulfill the same workflow. Port custom skills we own from their canonical
  sources, within the applicable workspace's data and access rules. Evaluate
  connections and authentication separately for each assistant, without
  copying credentials or expanding permissions.
- Decide whether each custom agent is still used; repair relevant links and
  expose equivalent role instructions to Codex. Audit hooks, plugins and
  permission-sensitive workflows, including terminal session status. Keep
  common scripts shared and adapt event and permission configuration per
  assistant. Test the behavior of each active workflow with safe fixtures.

### 4. Make Kata apps provider-aware

- Offer Claude first and Codex second on each interactive agent launch in
  Kata Tracker and Kata Apps. Use a shared launcher that preserves project
  working directories and passes prompts safely to the chosen assistant.
- Migrate interactive work launches, project kickoff, plan conversion, logical
  commits and deployment handoffs. Update the UI labels and reply instructions.
  Test both launch commands and verify the actual apps with both assistants.
- Unattended runs are deferred. Existing approvals bind Claude's command
  and permission rules. Define equivalent Codex restrictions, include the
  provider in approved terms, handle provider-specific output and session
  resume, and ask for fresh approval before switching existing scheduled runs.
  Prove enforcement and failure handling on invented schedules first.

### 5. Prevent drift (deferred)

- Extend Kata Apps' existing skill and project inventory to flag Claude-only
  instructions, missing Codex exposure, stale imports, duplicate skill names
  with different targets, broken links and stale generated guidance. Include
  both assistants' installed plugins and distinguish file presence from
  runtime verification.
- Add a cheap repeatable check for the shared setup and coverage of the active
  projects, run after setup or changing an instruction, skill or harness.
  Include fresh-session discovery and a small set of real workflow smoke tests
  after a harness upgrade. Use existing Kata tests and inventory instead of
  maintaining a second registry of projects and skills.

## Completion

Both assistants discover the relevant instructions and skills in the same
projects. A tracker can be opened, briefed, worked and rebuilt through either
assistant; the owner can launch either from the hub. Every active legacy
skill, command and integration has a tested equivalent or a recorded reason
it is out of use. Existing permissions and approved schedules have been
verified, and a shared-source change reaches both assistants without drift.

## Documentation

- [Agent skills in Codex](https://learn.chatgpt.com/docs/build-skills)
- [Codex project instructions](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
- [Codex hooks and trust](https://learn.chatgpt.com/docs/hooks)
- [Claude Code extensibility](https://code.claude.com/docs/en/features-overview)
