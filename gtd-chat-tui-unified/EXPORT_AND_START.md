# Exporting existing work vs starting from scratch

You **don’t have to build GTD from the ground up.** The plan reuses the existing scripts, config, and file layout. You only need to decide **where** that existing work lives relative to your new repo: either you **export** it into the new repo, or you **point** the new repo at it.

---

## Two ways to “start” in a new repo

### Option A: Export existing work into the new repo, then build the new layer there

**Use this when:** You want a **standalone** new repo that has everything (scripts, config, and the new service + TUI/chat) and does not depend on dotfiles.

1. **Export the current GTD system** into the new repo using the existing export project:
   - From this repo: `projects/gtd-export/` (see its README and `EXPORT_PLAN.md`).
   - Run the export (e.g. `./scripts/export-all.sh` from `projects/gtd-export/scripts/`) to copy GTD scripts, config, docs, etc. into a directory such as `~/code/gtd-organization-system` (or set `EXPORT_ROOT` to your new repo path).
   - That gives you a new repo (or folder) containing the **existing work** (bin scripts, zsh config, mcp, docs, etc.) with paths updated for the new location.

2. **Add the new layer in that same repo:**
   - Copy the contents of `projects/gtd-chat-tui-unified/` (this plan: README, PLAN, PHASES, CONTEXT, this file) into the new repo, e.g. under `docs/` or `projects/gtd-chat-tui-unified/`.
   - Implement the GTD service + TUI/chat per PLAN.md and PHASES.md. The service will call the **exported** scripts in the same repo (e.g. `./bin/gtd-capture`, `./bin/gtd-now`) using that repo as `GTD_BASE_DIR`.

**Result:** One self-contained repo with both the exported “old” infrastructure and the new service + TUI/chat. No dependency on dotfiles.

---

### Option B: New repo is only the new layer; point at existing work (no export)

**Use this when:** You’re fine with the new repo **depending on** the existing dotfiles (or an already-exported repo). You only want to build the new code in the new repo.

1. **Create a new repo** that will hold only:
   - The GTD service (e.g. `gtd_service.py` or `service/`).
   - The TUI changes or a new TUI that uses the service.
   - Chat tools (MCP/skills) that call the service.
   - This plan (copy `projects/gtd-chat-tui-unified/` into the new repo for reference).

2. **Do not copy** the existing bash scripts or config into this repo. Instead:
   - Set **`GTD_BASE_DIR`** (or equivalent) to the path where the existing GTD system lives, e.g.:
     - Your dotfiles repo: `~/code/dotfiles`, or
     - An already-exported repo: `~/code/gtd-organization-system`.
   - The GTD service runs subprocess calls (or reads files) under that path (e.g. `$GTD_BASE_DIR/bin/gtd-capture`, `$GTD_BASE_DIR/bin/gtd-now`, config under `$GTD_BASE_DIR/zsh/`, etc.).

3. **Implement** the service + TUI/chat per PLAN.md and PHASES.md. All calls to “existing” scripts and config go to `GTD_BASE_DIR`.

**Result:** New repo is only the new layer; existing work stays in dotfiles (or in another repo). You are **not** “exporting” the old work — you’re building the new layer and pointing it at the old one.

---

## Do I start building from the ground up?

- **Existing GTD (scripts, config, data):** **No.** You reuse it either by **exporting** it (Option A) or by **pointing** at it (Option B). You don’t reimplement capture, now, review, process from zero.
- **New code (service, TUI screens, chat tools):** **Yes.** You build that from the ground up in the new repo, following PLAN.md and PHASES.md. That new code is the only thing that’s “from scratch”; it **calls** the existing work.

---

## Quick reference

| Goal | Use |
|------|-----|
| Standalone new repo with everything | Option A: export via `projects/gtd-export`, then add service + TUI/chat in that repo. |
| New repo with only the new layer, existing work stays in dotfiles | Option B: create repo with only service + TUI/chat, set `GTD_BASE_DIR` to dotfiles (or prior export). |
| Where the export scripts live | This repo: `projects/gtd-export/` — see its README and `scripts/export-all.sh`. |

---

## Summary

- **Export existing work** when you want the new repo to be self-contained (Option A); use `projects/gtd-export` to do that.
- **Don’t export** when you’re only adding the new layer and are fine pointing at dotfiles or an existing export (Option B).
- In both cases you **reuse** the old infrastructure; you only decide whether it lives inside the new repo (export) or outside it (point at it).
