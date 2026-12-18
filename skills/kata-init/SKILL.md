---
name: kata-init
description: Set up or refresh Kata Engineering on this computer for Claude Code and Codex — skill links, the always-on Kata and owner files, and the tracker's session-start hook. Use after cloning or pulling this repository, or after editing KATA.md or the owner's file.
---

# kata-init

Run from this repository's root: `KATA_HOME="$(pwd -P)"`, the folder holding
`KATA.md` and `skills/`. Configure Claude if `~/.claude` exists, Codex if
`~/.codex` exists, or only the agent the user names. Use absolute paths.

1. **Skills.** Link every `skills/*/` into `<agent>/skills/<name>`
   (`ln -sfn`). Remove links there that point into this repository and no
   longer resolve. Where a real folder stands in the way, move it to
   `<agent>/backups/<name>-<timestamp>` first. Check with `file`, not `ls`:
   Finder aliases look like folders and agents do not follow them.
2. **Always-on text**: `KATA.md`, and `~/.kata/OWNER.md` when it exists (the
   owner's private file: what only they can tell an agent).
   - Claude: `~/.claude/CLAUDE.md` holds `@$KATA_HOME/KATA.md` and
     `@$HOME/.kata/OWNER.md`, once each.
   - Codex does not reliably resolve `@` lines: `~/.codex/AGENTS.md` holds the
     two files' text between `<!-- BEGIN KATA -->` and `<!-- END KATA -->`,
     replaced on every run.
   - Touch nothing else in those files.
3. **Session-start hook**: the command
   `python3 $KATA_HOME/skills/tracker/scripts/tracker.py brief --hook`, on
   `SessionStart`, in `~/.claude/settings.json` and `~/.codex/hooks.json`. It
   gives the agent the tracker's brief where there is one, and says nothing
   elsewhere. Merge with the hooks already there; keep one such entry,
   updated if the path changed.
4. **Old wiring**: remove `@…/AGENTS-patch.md` lines and blocks between
   `<!-- BEGIN KATA ENGINEERING` and `<!-- END KATA ENGINEERING -->`.
5. **Report**: the agents configured, links made or pruned, files changed,
   backups.

Never copy Kata files into a project: every project reads this repository
through the links, so an edit here reaches all of them.
