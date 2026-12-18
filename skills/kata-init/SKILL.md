---
name: kata-init
description: Set up or refresh Kata Engineering on this computer for Claude Code and Codex — skill links, the always-on Kata and owner files, and the tracker's session-start hook. Use after cloning or pulling this repository, or after editing KATA.md or the owner's file.
---

# kata-init

Run from this repository's root: `KATA_HOME="$(pwd -P)"`, the folder holding
`KATA.md` and `skills/`. Use `~/.claude` as the shared source even on a
Codex-only machine. Configure each installed agent's hook. Use absolute
paths for repository sources, relative links between agent directories.

1. **Skills.** Link every `skills/*/` into `~/.claude/skills/<name>`.
   Keep personal skill directories there too; move Codex-only personal
   skills there, preserving their resources. For each shared skill,
   `~/.agents/skills/<name>` links to the Claude entry. Leave managed
   built-in and synced skills alone. Prune old
   Kata-owned links in `~/.codex/skills` and broken links to this repository.
   Preserve existing skill content; move a real folder that conflicts into
   backups first. Check with `file`, since Finder aliases are not symlinks.
2. **Always-on text.** `~/.claude/CLAUDE.md` is canonical, and
   `~/.codex/AGENTS.md` a relative symlink to it. Merge any existing
   instructions before replacing duplicate files. Because Codex does not
   reliably resolve `@` imports, put the text of `KATA.md` and the private
   `~/.kata/OWNER.md` (if present) between `<!-- BEGIN KATA -->` and
   `<!-- END KATA -->` in Claude's file. Refresh that block on every run,
   replacing old imports and preserving all other instructions.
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
