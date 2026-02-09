"""
Minimal GTD TUI: Capture and What now, no bash wizards.
Uses service.capture() and service.what_now() so all interaction stays in the TUI.
"""
import textwrap
from rich.markup import escape as escape_markup
from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical, ScrollableContainer
from textual.widgets import Header, Footer, Static, Button, Input, Label, RichLog
from textual.binding import Binding
from textual.message import Message
from textual.events import Key

from service import (
    capture as gtd_capture,
    what_now as gtd_what_now,
    dashboard as gtd_dashboard,
    daily_log as gtd_daily_log,
    add_daily_log_entry as gtd_add_daily_log_entry,
    review_daily as gtd_review_daily,
    review_weekly as gtd_review_weekly,
    list_inbox as gtd_list_inbox,
    list_tasks as gtd_list_tasks,
    list_projects as gtd_list_projects,
    process_inbox_item as gtd_process_inbox_item,
    get_review_steps as gtd_get_review_steps,
    list_runbooks as gtd_list_runbooks,
    get_runbook_content as gtd_get_runbook_content,
    parse_runbook_steps as gtd_parse_runbook_steps,
)
from service.gtd_service import debug_data_dirs as gtd_debug_data_dirs, debug_ls as gtd_debug_ls, debug_file as gtd_debug_file
from service.gtd_commands import GTD_COMMANDS
from service.brag_book import list_wins as brag_book_list
from service.glossary import add_entry as glossary_add, list_entries as glossary_list, remove_entry as glossary_remove
from service.ponder_prompt import now_local_str
from service.tui_skills import list_all_skills as gtd_list_skills, get_skill_content as gtd_get_skill_content

CHAT_HINT = "/dashboard, /inbox, /what now, /daily log advice … Tab=complete, ↑↓=history"

# Process help: methodology → runbooks and skills
PROCESS_HELP_GTD = """[bold]GTD (Getting Things Done)[/bold]

Capture → Clarify → Organize → Reflect → Engage

• [bold]Capture:[/bold] capture <text> — get it out of your head
• [bold]Clarify:[/bold] inbox → process <n> <action> — decide what each item means
• [bold]Organize:[/bold] tasks, projects — put things where they belong
• [bold]Reflect:[/bold] review daily, review weekly — stay on top of your system
• [bold]Engage:[/bold] what now, dashboard — do the right thing at the right time

[bold]Runbooks:[/bold] runbook process-inbox-flow-runbook | daily-log-review-runbook | weekly-review-runbook | monthly-review-runbook | interactive-morning-review-runbook | interactive-daily-log-review-runbook | check-in-runbook

[dim]Type [bold]runbooks[/] to list all; [bold]runbook <name>[/] to start; [bold]runbook stop[/] to cancel.[/]"""

PROCESS_HELP_ZETTELKASTEN = """[bold]Zettelkasten / PKM (Personal Knowledge Management)[/bold]

Atomic notes, links, and Maps of Content (MOCs).

• [bold]Capture notes:[/bold] capture <text> — capture ideas as they arrive
• [bold]Create MOCs:[/bold] skill moc-creation — organize notes into maps
• [bold]Discover connections:[/bold] skill knowledge-discovery — find links between notes
• [bold]Progressive summarization:[/bold] skill progressive-summarization — distill and layer notes

[bold]Skills:[/bold] skill moc-creation | knowledge-discovery | progressive-summarization

[dim]Type [bold]skills[/] to list all; [bold]skill <name>[/] to open.[/]"""

PROCESS_HELP_SECOND_BRAIN = """[bold]Second Brain (PARA / CODE)[/bold]

Capture → Organize → Distill → Express

• [bold]Capture:[/bold] capture <text>, log <text> — capture and log as you go
• [bold]Organize:[/bold] skill area-review, progressive-summarization — structure your notes
• [bold]Distill:[/bold] skill progressive-summarization — highlight and summarize
• [bold]Express:[/bold] skill project-kickoff, express-phase — turn notes into output

[bold]Skills:[/bold] skill progressive-summarization | log-to-tasks | auto-task-creation-from-log | project-kickoff | area-review | express-phase

[dim]Type [bold]skills[/] to list all; [bold]runbooks[/] for guided flows.[/]"""

PROCESS_HELP_ALL = """[bold]Process help[/bold]

This system supports several methodologies. Use [bold]help <process>[/] for details:

  help gtd           Getting Things Done (capture, clarify, organize, reflect, engage)
  help zettelkasten  Zettelkasten / PKM (atomic notes, MOCs, linking)
  help second brain  Second Brain / PARA (capture, organize, distill, express)

Or browse directly:
  runbooks           List runbooks (step-by-step flows)
  skills             List skills (process guides and how-tos)"""


def _build_command_help() -> str:
    """Build help text from the GTD command registry (single source of truth)."""
    lines = ["Commands (type in chat at bottom):"]
    for primary, _handler, help_text, _aliases in GTD_COMMANDS:
        if primary in ("runbook", "skill"):
            lines.append(f"  {primary} <n> or <name>  {help_text}")
        elif primary in ("runbooks", "skills"):
            lines.append(f"  {primary} (list)         {help_text}")
        elif primary == "capture":
            lines.append(f"  capture <text>     {help_text}")
        else:
            name = primary.replace("_", " ")
            lines.append(f"  {name:<18} {help_text}")
    lines.append("  help               Show this help")
    lines.append("  commands           Same as help (list commands)")
    lines.append("  help gtd           GTD process + runbooks (capture, clarify, organize, reflect, engage)")
    lines.append("  help zettelkasten  Zettelkasten/PKM + skills (MOCs, linking, progressive summarization)")
    lines.append("  help second brain  Second Brain/PARA + skills (capture, organize, distill, express)")
    lines.append("  help processes     List all process help (GTD, Zettelkasten, Second Brain)")
    lines.append("  souls               List personas (1. 2. …); [bold]soul <n>[/] or [bold]soul <name>[/] to switch")
    lines.append("  soul [<n>|default]  Set current persona for [bold]advice[/]; no args = show current")
    lines.append("  advice <question>  Ask current persona (or default); [bold]advice @2 <q>[/] to pick for one question")
    lines.append("  skills              List available skills (from GTD API); then skill <n> or skill <name> to open")
    lines.append("  debug mounts        Show data dirs the API sees (GTD, Second Brain, daily logs); confirms view/mounts")
    lines.append("  debug ls <path>     List dir (e.g. /daily-logs, /gtd-data); path must be under a data dir")
    lines.append("  debug file <path>   View file (e.g. /daily-logs/2026-01-11.md); requires GTD API")
    lines.append("  tasks               List tasks (numbered); [bold]task <n>[/] to show item (requires GTD API)")
    lines.append("  projects            List projects (numbered); [bold]project <n>[/] to show item (requires GTD API)")
    lines.append("  process <n> <action>  Process inbox item n (after [bold]inbox[/]). Actions: complete, delete, reference, someday, project, task")
    lines.append("  complete <n>         Shorthand for process <n> complete")
    lines.append("  log <text>            Add a line to today's daily log (if supported by GTD API)")
    lines.append("  daily log advice      Get advice about what's in today's daily log (uses current soul, or daily log advice @n)")
    lines.append("  advice review         List items awaiting advice review (from advice worker); [bold]advice review <n>[/] view, [bold]advice review done <n>[/] mark reviewed (GTD API)")
    lines.append("  ponder               Trigger ponder cycle now (chat API only; persona reflects when idle)")
    lines.append("  status               Show chat queue & ponder state (MIQ, pondering, last run); chat API only")
    lines.append("  glossary             List shared terms (TOML). [bold]glossary add <term> | <definition> [| category][/], [bold]glossary remove <term>[/]")
    lines.append("  brag / wins          List recent wins (insights surfaced, memories saved)—record the system can share with you")
    lines.append("")
    lines.append("Tip: Use [bold]/command[/] (e.g. /dashboard, /inbox) to run directly. [bold]Tab[/] = complete. [bold]↑↓[/] = history.")
    return "\n".join(lines)


COMMAND_HELP = _build_command_help()


class WhatNowRefresh(Message):
    """Request refresh of What now block."""


class OllamaResult(Message):
    """Ollama completion result (from worker)."""
    def __init__(self, line: str, ok: bool, text: str, error: str | None, model: str, memory_saved: bool = False) -> None:
        self.line = line
        self.ok = ok
        self.text = text
        self.error = error
        self.model = model
        self.memory_saved = memory_saved
        super().__init__()


class PonderStatus(Message):
    """Chat API ponder state (for title bar). latest_ponder = most recent eureka moment to surface in chat. respondent_* = soul that added an insight."""
    def __init__(
        self,
        is_pondering: bool,
        started_at: float | None = None,
        last_ponder_at: float | None = None,
        miq: int = 0,
        latest_ponder: dict | None = None,
        respondent_soul: str | None = None,
        respondent_insight: str | None = None,
    ) -> None:
        self.is_pondering = is_pondering
        self.started_at = started_at
        self.last_ponder_at = last_ponder_at
        self.miq = miq
        self.latest_ponder = latest_ponder
        self.respondent_soul = respondent_soul
        self.respondent_insight = respondent_insight
        super().__init__()


class CaptureRow(Container):
    """Top row: capture input with button to the right."""

    def compose(self) -> ComposeResult:
        yield Horizontal(
            Input(placeholder="Capture to inbox (e.g. buy milk)", id="capture-input"),
            Button("Capture", variant="primary", id="capture-btn"),
            id="capture-row",
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id != "capture-btn":
            return
        inp = self.query_one("#capture-input", Input)
        text = (inp.value or "").strip()
        if not text:
            self.app.notify("Enter something to capture.", severity="warning")
            return
        inp.value = ""
        result = gtd_capture(text)
        if result.get("ok"):
            path = result.get("path") or "(saved)"
            self.app.notify(f"Captured: {path}", severity="information")
            self.app.post_message(WhatNowRefresh())
        else:
            self.app.notify(result.get("error", "Capture failed"), severity="error")


class MainContent(RichLog):
    """Middle: scrollable content (what-now, command output)."""

    def on_mount(self) -> None:
        self.load_what_now()

    def load_what_now(self) -> None:
        result = gtd_what_now()
        if isinstance(result, dict) and result.get("ok"):
            self.write(result.get("text", "(no output)"))
        else:
            err = result.get("error", "unknown") if isinstance(result, dict) else "unknown"
            # Wrap long errors (e.g. urlopen "Name or service not known") so full message is visible
            wrapped = textwrap.fill(str(err), width=72, replace_whitespace=False)
            self.write(f"Error loading what-now:\n{wrapped}")

    def append_command_result(self, command: str, output: str) -> None:
        ts = now_local_str()
        self.write(f"\n[dim]{ts}[/] [bold cyan]> {command}[/]\n")
        self.write(output)


class ChatInput(Container):
    """Bottom: chat/command input with hints in placeholder."""

    def compose(self) -> ComposeResult:
        yield Input(
            placeholder=CHAT_HINT,
            id="chat-input",
        )

    def on_key(self, event: Key) -> None:
        """Handle Tab (completion) and Up/Down (history) in chat input."""
        inp = self.query_one("#chat-input", Input)
        if not inp.has_focus:
            return
        if event.key == "tab":
            event.stop()
            event.prevent_default()
            self.app._complete_chat_input(inp)
            return
        if event.key == "up":
            hist = self.app._chat_history
            if not hist:
                return
            idx = self.app._chat_history_index
            if idx == -1:
                idx = len(hist) - 1
            else:
                idx = max(0, idx - 1)
            self.app._chat_history_index = idx
            inp.value = hist[idx]
            inp.cursor_position = len(inp.value)
            event.stop()
            event.prevent_default()
            return
        if event.key == "down":
            hist = self.app._chat_history
            idx = self.app._chat_history_index
            if idx == -1:
                return
            if idx >= len(hist) - 1:
                self.app._chat_history_index = -1
                inp.value = ""
            else:
                idx += 1
                self.app._chat_history_index = idx
                inp.value = hist[idx]
                inp.cursor_position = len(inp.value)
            event.stop()
            event.prevent_default()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        line = (event.value or "").strip()
        event.input.value = ""
        if not line:
            if self.app._runbook_session:
                self.app._runbook_step("")  # Enter with no text = advance to next step
            return
        if line.lower() in ("exit", "quit"):
            self.app.exit()
            return
        # If in runbook session: allow runbook stop/cancel to end without answering
        if self.app._runbook_session:
            r = line.lower().strip()
            if r in ("runbook stop", "runbook cancel", "runbook end"):
                self.app._runbook_stop()
                return
            self.app._runbook_step(line)
            return
        self.app.run_command(line)


def _common_prefix(strings: list[str]) -> str:
    if not strings:
        return ""
    prefix = strings[0]
    for s in strings[1:]:
        while not s.startswith(prefix) and prefix:
            prefix = prefix[:-1]
    return prefix


RUNBOOK_PLACEHOLDER = "Your response · Enter or n to continue · done or runbook stop to end"


class GTDUnifiedApp(App[None]):
    """GTD TUI: Capture row, middle content, chat/commands at bottom."""

    TITLE = "GTD"
    SUB_TITLE = "Capture · Chat · Commands"

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._runbook_session: dict | None = None  # {name, steps, index} when in runbook
        self._last_souls_list: list[str] = []  # ordered souls from last "souls" command (for advice @N)
        self._current_soul: str | None = None  # set by "soul <n>" or "soul <name>"; None = default (SOUL.md)
        self._ponder_started_at: float | None = None  # Unix time when current ponder started (for count-up)
        self._ponder_timer = None  # set_interval handle for ponder count-up tick
        self._thinking_started_at: float | None = None  # when we sent a message and are waiting for response
        self._thinking_timer = None  # set_interval handle for thinking count-up tick
        self._chat_history: list[str] = []  # submitted commands (oldest first); up/down browse this
        self._chat_history_index: int = -1  # -1 = not browsing; 0..len-1 = showing history[n]
        self._last_inbox_list: list[str] = []  # ordered inbox item names from last "inbox"
        self._last_tasks_list: list[str] = []  # ordered task lines from last "tasks"
        self._last_projects_list: list[str] = []  # ordered project lines from last "projects"
        self._last_advice_review_list: list[dict] = []  # advice results from last "advice review" (id, persona, preview, etc.)
        self._miq_in_title: int = 0  # messages in queue (from chat API ponder-status)
        self._last_shown_ponder_at: str | None = None  # avoid re-showing same eureka moment
    CSS = """
    Screen {
        layout: vertical;
    }
    #main {
        height: 1fr;
        min-height: 28;
        padding: 1 2;
        layout: vertical;
    }
    #capture-row {
        height: auto;
        padding: 0 0 1 0;
        border-bottom: solid $primary;
    }
    #capture-row Input {
        width: 1fr;
        min-width: 20;
    }
    #capture-row Button {
        margin-left: 1;
    }
    /* Middle content area: 80% of main area height */
    #content-area {
        height: 80%;
        padding: 1 0;
        border-bottom: solid $primary-darken-1;
    }
    MainContent {
        height: 100%;
        scrollbar-size: 1 0;
        padding: 0 1;
    }
    ChatInput {
        height: auto;
        padding: 1 0 0 0;
    }
    #chat-input {
        width: 1fr;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("r", "refresh_what_now", "Refresh"),
        Binding("c", "focus_content", "Scroll content"),
    ]

    def _get_completions(self) -> list[str]:
        """Build list of completions: commands (with and without /) + runbook X + skill X."""
        base = [
            "capture ",
            "what now",
            "dashboard",
            "inbox",
            "process ",
            "complete ",
            "tasks",
            "task ",
            "projects",
            "project ",
            "daily log",
            "daily log advice",
            "log",
            "log ",
            "context",
            "review daily",
            "review weekly",
            "advice",
            "advice ",
            "advice review",
            "advice review ",
            "advice review done ",
            "advice @",
            "souls",
            "soul",
            "soul ",
            "skills",
            "skill ",
            "ponder",
            "status",
            "queue",
            "miq",
            "glossary",
            "glossary add ",
            "glossary remove ",
            "brag",
            "wins",
            "help",
            "help gtd",
            "help zettelkasten",
            "help second brain",
            "help processes",
            "commands",
            "exit",
            "quit",
        ]
        # Slash-prefixed so /d → /dashboard, /c → /capture etc.
        slash_cmds = [
            "/capture ",
            "/what now",
            "/dashboard",
            "/inbox",
            "/process ",
            "/complete ",
            "/tasks",
            "/task ",
            "/projects",
            "/project ",
            "/daily log",
            "/daily log advice",
            "/log",
            "/log ",
            "/context",
            "/review daily",
            "/review weekly",
            "/advice ",
            "/advice review",
            "/advice review ",
            "/advice review done ",
            "/advice @",
            "/souls",
            "/soul",
            "/soul ",
            "/skills",
            "/skill ",
            "/ponder",
            "/status",
            "/glossary",
            "/glossary add ",
            "/glossary remove ",
            "/brag",
            "/wins",
            "/queue",
            "/miq",
            "/help",
            "/help gtd",
            "/help zettelkasten",
            "/help second brain",
            "/help processes",
            "/commands",
            "/debug mounts",
            "/debug ls ",
            "/debug file ",
        ]
        runbooks = gtd_list_runbooks()
        skills = gtd_list_skills()
        runbook_cmds = [f"runbook {r}" for r in runbooks] + ["runbook stop", "runbook cancel", "runbook end"]
        return base + slash_cmds + runbook_cmds + [f"skill {s}" for s in skills]

    def _complete_chat_input(self, inp: Input) -> None:
        value = (inp.value or "").strip()
        completions = self._get_completions()
        # Match prefix: value may be "dash" or "/dash"
        matches = [c for c in completions if c.lower().startswith(value.lower())]
        if not matches:
            return
        if len(matches) == 1:
            inp.value = matches[0]
        else:
            prefix = _common_prefix(matches)
            if prefix and prefix != value:
                inp.value = prefix
            else:
                # Cycle through matches: if current value is a match, go to next; else first
                try:
                    idx = matches.index(value) if value in matches else -1
                    inp.value = matches[(idx + 1) % len(matches)]
                except ValueError:
                    inp.value = matches[0]
        # Cursor at end so typing continues naturally (e.g. after "capture ")
        inp.cursor_position = len(inp.value)

    def on_mount(self) -> None:
        from service import chat_client
        if chat_client.use_chat_api():
            self.set_interval(2, self._ponder_poll, name="ponder-status")

    def _ponder_poll(self) -> None:
        """Trigger a worker to fetch ponder status and post PonderStatus (updates title bar)."""
        self.run_worker(self._fetch_ponder_status())

    async def _fetch_ponder_status(self) -> None:
        import asyncio
        from service import chat_client
        loop = asyncio.get_event_loop()
        status = await loop.run_in_executor(None, chat_client.get_ponder_status)
        if status is not None:
            self.post_message(PonderStatus(
                status.get("is_pondering", False),
                started_at=status.get("ponder_started_at"),
                last_ponder_at=status.get("last_ponder_at"),
                miq=status.get("miq", 0),
                latest_ponder=status.get("latest_ponder"),
                respondent_soul=status.get("respondent_soul"),
                respondent_insight=status.get("respondent_insight"),
            ))

    def _ponder_elapsed(self) -> str:
        """Format elapsed seconds since _ponder_started_at as M:SS."""
        import time
        if self._ponder_started_at is None:
            return "0:00"
        secs = max(0, int(time.time() - self._ponder_started_at))
        m, s = divmod(secs, 60)
        return f"{m}:{s:02d}"

    def _thinking_elapsed(self) -> str:
        """Format elapsed seconds since _thinking_started_at as M:SS."""
        import time
        if self._thinking_started_at is None:
            return "0:00"
        secs = max(0, int(time.time() - self._thinking_started_at))
        m, s = divmod(secs, 60)
        return f"{m}:{s:02d}"

    def _start_thinking(self) -> None:
        """Show 'Thinking…' in title bar and start count-up (when sending to chat API or Ollama)."""
        import time
        self._thinking_started_at = time.time()
        base = f"Thinking… {self._thinking_elapsed()}"
        self.sub_title = f"{base} · MIQ: {self._miq_in_title}" if self._miq_in_title > 0 else base
        if self._thinking_timer is None:
            self._thinking_timer = self.set_interval(1, self._thinking_tick, name="thinking-count-up")

    def _thinking_tick(self) -> None:
        """Update subtitle with thinking count-up (called every 1s while waiting for response)."""
        if self._thinking_started_at is not None:
            base = f"Thinking… {self._thinking_elapsed()}"
            self.sub_title = f"{base} · MIQ: {self._miq_in_title}" if self._miq_in_title > 0 else base

    def _stop_thinking(self) -> None:
        """Clear thinking state and restore subtitle (ponder state or default)."""
        self._thinking_started_at = None
        if self._thinking_timer is not None:
            self._thinking_timer.stop()
            self._thinking_timer = None
        if self._ponder_started_at is not None:
            self.sub_title = f"Pondering… {self._ponder_elapsed()}"
        else:
            self.sub_title = self.SUB_TITLE

    def _ponder_tick(self) -> None:
        """Update subtitle with ponder count-up (called every 1s while pondering)."""
        if self._ponder_started_at is not None:
            base = f"Pondering… {self._ponder_elapsed()}"
            self.sub_title = f"{base} · MIQ: {self._miq_in_title}" if self._miq_in_title > 0 else base

    def _format_last_pondered(self, last_ponder_at: float | None) -> str:
        """Format 'last pondered' for title bar: Just now, 2m ago, 1h ago, etc."""
        if last_ponder_at is None:
            return ""
        import time
        secs = max(0, int(time.time() - last_ponder_at))
        if secs < 60:
            return "Just now"
        if secs < 3600:
            return f"{secs // 60}m ago"
        if secs < 86400:
            return f"{secs // 3600}h ago"
        return f"{secs // 86400}d ago"

    def _is_human_focused(self, s: str) -> bool:
        """True if text appears to be advice for the human (nudges, prompts, suggestions)."""
        if not s or len(s) < 10:
            return False
        lower = s.lower()
        keywords = ("you", "try", "nudge", "log", "capture", "prompt", "want", "could", "consider", "ask", "suggest", "help", "add", "start", "empty", "gentle", "small", "next", "one thing")
        return sum(1 for k in keywords if k in lower) >= 1

    def on_ponder_status(self, msg: PonderStatus) -> None:
        """Update subtitle when backend is pondering; run count-up timer; show last pondered when idle; show MIQ when > 0. Surface new eureka moments in chat."""
        self._miq_in_title = getattr(msg, "miq", 0)
        latest = getattr(msg, "latest_ponder", None)
        if latest and isinstance(latest, dict):
            at = latest.get("at", "")
            insight = (latest.get("insight") or "").strip()
            text = (latest.get("text") or "").strip()
            ponder_content = insight if insight else (text if self._is_human_focused(text) else None)
            respondent_soul = getattr(msg, "respondent_soul", None)
            respondent_insight = (getattr(msg, "respondent_insight", None) or "").strip()
            parts = []
            if ponder_content:
                parts.append(f"[bold cyan]Ponder (to you):[/]\n{ponder_content}")
            if respondent_soul and respondent_insight:
                parts.append(f"[bold cyan]{respondent_soul} (to ponder):[/]\n{respondent_insight}")
            content_to_show = "\n\n".join(parts) if parts else None
            if content_to_show and at != self._last_shown_ponder_at:
                self._last_shown_ponder_at = at
                main_content = self.query_one("#main-content", MainContent)
                main_content.write(f"\n💡 [dim]Ponder ({at}):[/]\n\n{content_to_show}\n\n")
        if self._thinking_started_at is not None:
            return  # keep "Thinking…" in title bar until response arrives
        if msg.is_pondering:
            self._ponder_started_at = msg.started_at
            base = f"Pondering… {self._ponder_elapsed()}"
            self.sub_title = f"{base} · MIQ: {self._miq_in_title}" if self._miq_in_title > 0 else base
            if self._ponder_timer is None:
                self._ponder_timer = self.set_interval(1, self._ponder_tick, name="ponder-count-up")
        else:
            self._ponder_started_at = None
            if self._ponder_timer is not None:
                self._ponder_timer.stop()
                self._ponder_timer = None
            parts = [self.SUB_TITLE]
            if self._miq_in_title > 0:
                parts.append(f"MIQ: {self._miq_in_title}")
            ago = self._format_last_pondered(msg.last_ponder_at)
            if ago:
                parts.append(f"Last pondered: {ago}")
            self.sub_title = " · ".join(parts)

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Container(id="main"):
            yield CaptureRow()
            with ScrollableContainer(id="content-area"):
                yield MainContent(id="main-content", markup=True, wrap=True)
            yield ChatInput()
        yield Footer()

    def _resolve_runbook_question(self, runbook_name: str, step_index: int, title: str, question: str) -> str:
        """Resolve placeholders in step question using GTD data (e.g. daily log)."""
        # Log-capture runbook Step 1: load today's log and show a brief summary
        if runbook_name == "log-capture-runbook" and step_index == 0:
            result = gtd_daily_log("today")
            if result.get("ok") and result.get("text"):
                text = (result.get("text") or "").strip()
                lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
                entry_count = len(lines)
                first_line = (lines[0][:80] + "…") if lines and len(lines[0]) > 80 else (lines[0] if lines else "")
                summary = f"[dim]Recent log loaded: {entry_count} entries today.[/]"
                if first_line:
                    summary += f" [dim]Latest: {first_line}[/]"
                return f"{summary}\n\n{question}"
            return f"[dim]Recent log: empty or unavailable.[/]\n\n{question}"

        # Interactive daily log review Step 2: inject full log and entry count
        if runbook_name == "interactive-daily-log-review-runbook" and step_index == 1:
            result = gtd_daily_log("today")
            log_text = result.get("text", "").strip() if result.get("ok") else ""
            if not log_text:
                log_text = "(no log entries today)"
            else:
                max_log_chars = 600
                if len(log_text) > max_log_chars:
                    log_text = log_text[:max_log_chars].rstrip() + "\n… (truncated)"
            entry_count = len([l for l in (result.get("text", "") or "").splitlines() if l.strip()])
            question = question.replace("[review log content]", log_text)
            question = question.replace("[X entries/activities]", f"{entry_count} entries")
            return question

        return question

    def _runbook_start(self, name: str) -> bool:
        """Start interactive runbook. Returns True if started, False if no steps."""
        result = gtd_get_runbook_content(name)
        if not result.get("ok"):
            return False
        steps = gtd_parse_runbook_steps(result.get("text", ""))
        if not steps:
            return False
        self._runbook_session = {"name": name, "steps": steps, "index": 0}
        content = self.query_one("#main-content", MainContent)
        content.write(f"\n[bold green]Runbook: {name}[/] [dim](interactive, step 1 of {len(steps)})[/]\n")
        title, question = steps[0]
        question = self._resolve_runbook_question(name, 0, title, question)
        content.write(f"\n[bold]Step 1: {title}[/]\n\n{question}\n\n[dim]→ Press Enter or n to continue; or type your answer. done or runbook stop to end.[/]\n")
        inp = self.query_one("#chat-input", Input)
        inp.placeholder = RUNBOOK_PLACEHOLDER
        return True

    def _runbook_stop(self) -> None:
        """Cancel the current runbook session (no step response)."""
        if not self._runbook_session:
            return
        self._runbook_session = None
        content = self.query_one("#main-content", MainContent)
        content.write("\n[dim]Runbook cancelled.[/]\n")
        self.query_one("#chat-input", Input).placeholder = CHAT_HINT

    def _runbook_step(self, response: str) -> None:
        """Handle user response and show next step or end runbook."""
        if not self._runbook_session:
            return
        r = response.lower().strip()
        if r in ("done", "end", "exit runbook", "runbook stop", "runbook cancel", "runbook end"):
            self._runbook_session = None
            content = self.query_one("#main-content", MainContent)
            content.write("\n[dim]Runbook ended.[/]\n")
            self.query_one("#chat-input", Input).placeholder = CHAT_HINT
            return
        # n/next or c/continue or empty (Enter) = advance without recording a response
        if r in ("n", "next", "c", "continue", ""):
            response = ""  # don't echo "You: ..."
        name = self._runbook_session["name"]
        steps = self._runbook_session["steps"]
        idx = self._runbook_session["index"]
        content = self.query_one("#main-content", MainContent)
        if response:
            content.write(f"\n[dim]{now_local_str()} You:[/] {response}\n")
            # Log-capture runbook Step 4: add the response to today's daily log
            if name == "log-capture-runbook" and idx == 3:
                result = gtd_add_daily_log_entry(response.strip())
                if result.get("ok"):
                    content.write(f"\n[bold green]Logged to today's daily log.[/]\n")
                else:
                    content.write(f"\n[dim]Could not add to log: {result.get('error', 'unknown')}[/]\n")
        idx += 1
        self._runbook_session["index"] = idx
        if idx >= len(steps):
            self._runbook_session = None
            content.write("\n[bold green]Runbook complete![/]\n")
            self.query_one("#chat-input", Input).placeholder = CHAT_HINT
            return
        title, question = steps[idx]
        question = self._resolve_runbook_question(name, idx, title, question)
        content.write(f"\n[bold]Step {idx + 1}: {title}[/]\n\n{question}\n\n[dim]({idx + 1} of {len(steps)}) — Type your answer and Enter, or Enter/n for next, runbook stop to cancel.[/]\n")

    def run_command(self, line: str) -> None:
        content = self.query_one("#main-content", MainContent)
        # Allow /command so e.g. /dashboard runs directly without Ollama
        if line.startswith("/"):
            line = line[1:].strip()
        # Add to history for Up/Down browsing (cap at 100)
        if line:
            self._chat_history.append(line)
            if len(self._chat_history) > 100:
                self._chat_history.pop(0)
        self._chat_history_index = -1
        lower = line.lower().strip()
        if lower == "help" or lower == "commands":
            content.append_command_result(line, COMMAND_HELP.strip())
            return
        if lower == "help gtd":
            content.append_command_result(line, PROCESS_HELP_GTD.strip())
            return
        if lower == "help zettelkasten":
            content.append_command_result(line, PROCESS_HELP_ZETTELKASTEN.strip())
            return
        if lower == "help second brain":
            content.append_command_result(line, PROCESS_HELP_SECOND_BRAIN.strip())
            return
        if lower == "help processes":
            content.append_command_result(line, PROCESS_HELP_ALL.strip())
            return
        if lower == "what now":
            result = gtd_what_now()
            if isinstance(result, dict) and result.get("ok"):
                content.append_command_result(line, result.get("text", ""))
            else:
                err = result.get("error", "failed") if isinstance(result, dict) else "failed"
                content.append_command_result(line, f"Error: {err}")
            return
        if lower == "dashboard":
            result = gtd_dashboard()
            if result.get("ok"):
                content.append_command_result(line, result.get("text", ""))
            else:
                content.append_command_result(line, result.get("error", "failed"))
            return
        if lower == "glossary":
            content.append_command_result(line, glossary_list())
            return
        if lower in ("brag", "wins"):
            content.append_command_result(line, brag_book_list(limit=50))
            return
        if lower.startswith("glossary add "):
            rest = line[12:].strip()  # "term | definition" or "term | definition | category"
            if " | " not in rest:
                content.append_command_result(line, "Usage: glossary add <term> | <definition> [| category]")
            else:
                parts = rest.split(" | ", 2)
                term = parts[0].strip()
                definition = (parts[1] if len(parts) > 1 else "").strip()
                category = (parts[2] if len(parts) > 2 else "personal").strip() or "personal"
                msg = glossary_add(term, definition, category)
                content.append_command_result(line, msg)
            return
        if lower.startswith("glossary remove "):
            term = line[15:].strip()
            if not term:
                content.append_command_result(line, "Usage: glossary remove <term>")
            else:
                msg = glossary_remove(term)
                content.append_command_result(line, msg)
            return
        if lower == "inbox":
            result = gtd_list_inbox()
            items = result.get("items") or []
            self._last_inbox_list = items
            if result.get("error"):
                content.append_command_result(line, result.get("error", ""))
                return
            if not items:
                content.append_command_result(line, result.get("text", "Inbox (empty)"))
                return
            numbered = "\n".join(f"  {i}. {name}" for i, name in enumerate(items[:50], 1))
            hint = f"\n\n[dim]process <n> <action> or complete <n> (e.g. process 2 complete, complete 1). Actions: complete, delete, reference, someday, project, task.[/]" if items else ""
            content.append_command_result(line, f"Inbox ({len(items)} items):\n{numbered}{hint}")
            return
        # Process inbox: process <n> <action> or complete <n> (shorthand for process <n> complete)
        if lower.startswith("process ") or lower.startswith("complete "):
            is_complete = lower.startswith("complete ")
            rest = (line[8:].strip() if is_complete else line[7:].strip()).strip()
            if is_complete:
                parts = rest.split()
                if not parts:
                    content.append_command_result(line, "Usage: complete <n> (e.g. complete 2). Type [bold]inbox[/] first.")
                    return
                item_ref, action = parts[0], "complete"
            else:
                parts = rest.split(maxsplit=1)
                if len(parts) < 2:
                    content.append_command_result(line, "Usage: process <n> <action> (e.g. process 2 complete). Actions: complete, delete, reference, someday, project, task.")
                    return
                item_ref, action = parts[0], parts[1].lower().strip()
            if action not in ("complete", "delete", "reference", "someday", "project", "task"):
                content.append_command_result(line, f"Unknown action [bold]{escape_markup(action)}[/]. Use: complete, delete, reference, someday, project, task.")
                return
            # Resolve item_ref (number or filename) to item_id for API
            if item_ref.isdigit():
                idx = int(item_ref)
                if not self._last_inbox_list:
                    content.append_command_result(line, "No inbox list. Type [bold]inbox[/] first.")
                    return
                if not (1 <= idx <= len(self._last_inbox_list)):
                    content.append_command_result(line, f"Invalid number. Use 1–{len(self._last_inbox_list)}.")
                    return
                item_id = self._last_inbox_list[idx - 1]
            else:
                item_id = item_ref
            result = gtd_process_inbox_item(item_id, action)
            if result.get("ok"):
                self._last_inbox_list = [x for x in self._last_inbox_list if x != item_id]
                content.append_command_result(line, f"Processed item [bold]{escape_markup(str(item_id))}[/] as [bold]{action}[/]. " + (f"Path: {result.get('path', '')}" if result.get("path") else ""))
                self.post_message(WhatNowRefresh())
            else:
                content.append_command_result(line, result.get("error", "Process failed"))
            return
        # Tasks: list (numbered) or task <n> to show item
        if lower == "tasks" or lower == "task":
            result = gtd_list_tasks()
            if result.get("error"):
                content.append_command_result(line, result.get("error", ""))
                return
            text = (result.get("text") or "").strip()
            lines_list = [ln.strip() for ln in text.splitlines() if ln.strip()]
            self._last_tasks_list = lines_list
            if not lines_list:
                content.append_command_result(line, text or "No tasks.")
                return
            numbered = "\n".join(f"  {i}. {ln}" for i, ln in enumerate(lines_list[:80], 1))
            content.append_command_result(line, f"Tasks:\n{numbered}\n\n[dim]task <n> to show item n (e.g. task 2).[/]")
            return
        if lower.startswith("task "):
            rest = line[5:].strip()
            if not self._last_tasks_list:
                content.append_command_result(line, "No task list. Type [bold]tasks[/] first.")
                return
            if rest.isdigit():
                idx = int(rest)
                if 1 <= idx <= len(self._last_tasks_list):
                    content.append_command_result(line, f"Task {idx}:\n\n{self._last_tasks_list[idx - 1]}")
                else:
                    content.append_command_result(line, f"Invalid number. Use 1–{len(self._last_tasks_list)}.")
            else:
                content.append_command_result(line, "Usage: task <number> (e.g. task 2). Type [bold]tasks[/] to see the list.")
            return
        # Projects: list (numbered) or project <n> to show item
        if lower == "projects" or lower == "project":
            result = gtd_list_projects()
            if result.get("error"):
                content.append_command_result(line, result.get("error", ""))
                return
            text = (result.get("text") or "").strip()
            lines_list = [ln.strip() for ln in text.splitlines() if ln.strip()]
            self._last_projects_list = lines_list
            if not lines_list:
                content.append_command_result(line, text or "No projects.")
                return
            numbered = "\n".join(f"  {i}. {ln}" for i, ln in enumerate(lines_list[:80], 1))
            content.append_command_result(line, f"Projects:\n{numbered}\n\n[dim]project <n> to show item n (e.g. project 2).[/]")
            return
        if lower.startswith("project "):
            rest = line[8:].strip()
            if not self._last_projects_list:
                content.append_command_result(line, "No project list. Type [bold]projects[/] first.")
                return
            if rest.isdigit():
                idx = int(rest)
                if 1 <= idx <= len(self._last_projects_list):
                    content.append_command_result(line, f"Project {idx}:\n\n{self._last_projects_list[idx - 1]}")
                else:
                    content.append_command_result(line, f"Invalid number. Use 1–{len(self._last_projects_list)}.")
            else:
                content.append_command_result(line, "Usage: project <number> (e.g. project 2). Type [bold]projects[/] to see the list.")
            return
        if lower == "daily log" or lower == "log":
            result = gtd_daily_log("today")
            if result.get("ok"):
                content.append_command_result(line, result.get("text", "") or "(no entries)")
            else:
                content.append_command_result(line, result.get("error", "failed"))
            return
        # Check "daily log advice" before generic "daily log <date>" so "advice @spongebob" isn't parsed as date
        if lower == "daily log advice" or lower == "advice daily log" or lower.startswith("daily log advice ") or lower.startswith("advice daily log "):
            rest = (line[16:].strip() if lower.startswith("daily log advice") else line[15:].strip()).strip()
            soul: str | None = self._current_soul
            if rest.startswith("@"):
                idx = rest.find(" ")
                if idx >= 0:
                    ref = rest[1:idx].strip()
                else:
                    ref = rest[1:].strip()
                if ref.isdigit():
                    n = int(ref)
                    if self._last_souls_list and 1 <= n <= len(self._last_souls_list):
                        soul = self._last_souls_list[n - 1]
                    else:
                        content.append_command_result(
                            line,
                            "Invalid soul number. Type [bold]souls[/] to see the numbered list."
                            + (f" (1–{len(self._last_souls_list)})" if self._last_souls_list else ""),
                        )
                        return
                else:
                    soul = ref or None
            r = gtd_daily_log("today")
            if not r.get("ok"):
                content.append_command_result(line, r.get("error", "Could not load daily log."))
                return
            log_text = (r.get("text", "") or "").strip()
            if not log_text:
                question = "My daily log for today is empty. Give me advice on how to start my day, what to capture, or how to plan."
            else:
                max_log = 3000
                if len(log_text) > max_log:
                    log_text = log_text[:max_log].rstrip() + "\n… (truncated)"
                question = f"Review the following and give me advice, reflections, or suggestions based on what you see:\n\n{log_text}"
            from service import chat_client, ollama
            if chat_client.use_chat_api():
                content.append_command_result(line, "[dim]Getting advice on daily log (chat API)…[/]")
            else:
                content.append_command_result(line, "[dim]Getting advice on daily log (Ollama)…[/]")
            self._start_thinking()
            async def _run_daily_log_advice() -> None:
                await self._advice_worker(question, line, soul=soul)
            self.run_worker(_run_daily_log_advice)
            return
        if lower.startswith("daily log "):
            date = line[10:].strip()
            if date:
                result = gtd_daily_log(date)
                if result.get("ok"):
                    content.append_command_result(line, result.get("text", "") or "(no entries)")
                else:
                    content.append_command_result(line, result.get("error", "failed"))
                return
        if lower.startswith("log "):
            entry = line[4:].strip()
            if not entry:
                content.append_command_result(line, "Usage: log <text> — adds a line to today's daily log.")
                return
            result = gtd_add_daily_log_entry(entry)
            if result.get("ok"):
                content.append_command_result(line, "Added to today's log.")
            else:
                content.append_command_result(line, result.get("error", "Failed to add to log."))
            return
        if lower == "context":
            from service.ollama_tools import get_gtd_context
            text = get_gtd_context(2000)
            content.append_command_result(line, text or "(no context)")
            return
        # Debug: data dirs (mounts), list dir, view file — require GTD API
        if lower == "debug mounts" or lower == "debug data_dirs":
            r = gtd_debug_data_dirs()
            if r.get("error"):
                content.append_command_result(line, f"Error: {r['error']}")
                return
            lines_out = [r.get("note", ""), ""]
            for d in r.get("data_dirs", []):
                exists = "✓" if d.get("exists") else "✗"
                lines_out.append(f"  {exists} {d.get('name', '')}: {d.get('path', '')}")
            content.append_command_result(line, "\n".join(lines_out))
            return
        if lower.startswith("debug ls "):
            path = line[9:].strip()  # after "debug ls "
            if not path:
                content.append_command_result(line, "Usage: /debug ls <path> (e.g. /daily-logs, /gtd-data)")
                return
            r = gtd_debug_ls(path)
            if not r.get("ok"):
                content.append_command_result(line, r.get("error", "list failed"))
                return
            lines_out = [f"  {r.get('path', '')}", ""]
            for e in r.get("entries", []):
                t, n, s = e.get("type", "?"), e.get("name", ""), e.get("size")
                line_f = f"    {t}  {n}"
                if s is not None and t == "file":
                    line_f += f"  ({s} bytes)"
                lines_out.append(line_f)
            content.append_command_result(line, "\n".join(lines_out))
            return
        if lower.startswith("debug file "):
            path = line[11:].strip()  # after "debug file "
            if not path:
                content.append_command_result(line, "Usage: /debug file <path> (e.g. /daily-logs/2026-01-11.md)")
                return
            r = gtd_debug_file(path)
            if not r.get("ok"):
                content.append_command_result(line, r.get("error", "read failed"))
                return
            content.append_command_result(line, r.get("content", "(empty)"))
            return
        if lower == "review daily":
            steps_r = gtd_get_review_steps("daily")
            if steps_r.get("ok") and steps_r.get("steps"):
                steps = steps_r["steps"]
                content.append_command_result(line, f"[dim]Guided review ({len(steps)} steps)[/]\n\n" + "\n".join(f"  {i}. {s.get('title', s.get('description', ''))}" for i, s in enumerate(steps, 1)))
                content.write("\n[dim]Running daily review…[/]\n\n")
            result = gtd_review_daily()
            if result.get("ok"):
                content.write(result.get("text", ""))
            else:
                content.write(result.get("error", "failed"))
            return
        if lower == "review weekly":
            steps_r = gtd_get_review_steps("weekly")
            if steps_r.get("ok") and steps_r.get("steps"):
                steps = steps_r["steps"]
                content.append_command_result(line, f"[dim]Guided review ({len(steps)} steps)[/]\n\n" + "\n".join(f"  {i}. {s.get('title', s.get('description', ''))}" for i, s in enumerate(steps, 1)))
                content.write("\n[dim]Running weekly review…[/]\n\n")
            result = gtd_review_weekly()
            if result.get("ok"):
                content.write(result.get("text", ""))
            else:
                content.write(result.get("error", "failed"))
            return
        if lower == "ponder":
            from service import chat_client
            if not chat_client.use_chat_api():
                content.append_command_result(line, "Ponder requires chat API (CHAT_API_URL). Run with Docker or set CHAT_API_URL.")
                return
            r = chat_client.trigger_ponder()
            if r.get("ok"):
                content.append_command_result(line, f"[green]{r.get('message', 'Ponder started')}[/]. [dim]Watch the title bar for 'Pondering…' status.[/]")
                # Immediate status fetch + follow-ups so title bar updates even if server is briefly delayed
                self.run_worker(self._fetch_ponder_status())
                self.set_timer(0.5, lambda: self.run_worker(self._fetch_ponder_status()), name="ponder-status-followup-1")
                self.set_timer(1.5, lambda: self.run_worker(self._fetch_ponder_status()), name="ponder-status-followup-2")
            else:
                content.append_command_result(line, f"Error: {r.get('message', 'unknown')}")
            return
        if lower in ("status", "queue", "miq"):
            from service import chat_client
            if not chat_client.use_chat_api():
                content.append_command_result(line, "Queue/ponder status requires chat API (CHAT_API_URL). Run with Docker or set CHAT_API_URL.")
                return
            st = chat_client.get_ponder_status()
            if st is None:
                content.append_command_result(line, "Could not reach chat API (GET /ponder-status).")
                return
            miq = st.get("miq", 0)
            is_pondering = st.get("is_pondering", False)
            ponder_count = st.get("ponder_count", 0)
            last_iso = st.get("last_ponder_iso") or ""
            secs_next = st.get("seconds_until_next_ponder")
            lines_out = [
                "[bold]Chat queue & ponder[/]",
                "",
                f"  MIQ (messages in queue): [bold]{miq}[/]  — advice/complete requests waiting or in progress",
                f"  Pondering now: [bold]{'yes' if is_pondering else 'no'}[/]",
                f"  Ponder count: {ponder_count}",
            ]
            if last_iso:
                lines_out.append(f"  Last pondered: {last_iso}")
            if secs_next is not None and not is_pondering:
                lines_out.append(f"  Seconds until next ponder: {secs_next}")
            lines_out.append("")
            lines_out.append("[dim]Tip: MIQ also appears in the title bar when > 0. Use [bold]status[/] or [bold]queue[/] anytime.[/]")
            content.append_command_result(line, "\n".join(lines_out))
            return
        if lower.startswith("capture "):
            text = line[8:].strip()
            if not text:
                content.append_command_result(line, "Usage: capture <text>")
                return
            result = gtd_capture(text)
            if result.get("ok"):
                path = result.get("path") or "(saved)"
                content.append_command_result(line, f"Captured: {path}")
                self.post_message(WhatNowRefresh())
            else:
                content.append_command_result(line, result.get("error", "Capture failed"))
            return
        if lower == "runbook" or lower == "runbooks" or lower.startswith("runbook "):
            rest = (line[8:].strip() if len(line) > 7 else "").strip() if lower.startswith("runbook ") else ""
            if rest.lower() in ("stop", "cancel", "end"):
                if not self._runbook_session:
                    content.append_command_result(line, "No runbook in progress.")
                else:
                    self._runbook_stop()
                return
            runbooks = gtd_list_runbooks()
            if not runbooks:
                content.append_command_result(line, "No runbooks found.")
                return
            if not rest or rest.lower() in ("list", "ls"):
                numbered = "\n".join(f"  {i}. {r}" for i, r in enumerate(runbooks, 1))
                content.append_command_result(
                    line,
                    f"Select by number or name:\n{numbered}\n\nType: runbook <number> or runbook <name>"
                )
                return
            # Try number first (e.g. "runbook 2")
            if rest.isdigit():
                idx = int(rest)
                if 1 <= idx <= len(runbooks):
                    rest = runbooks[idx - 1]
                else:
                    content.append_command_result(line, f"Invalid number. Use 1–{len(runbooks)}.")
                    return
            if self._runbook_start(rest):
                return
            result = gtd_get_runbook_content(rest)
            if result.get("ok"):
                content.append_command_result(line, result.get("text", "")[:8000])
            else:
                content.append_command_result(line, result.get("error", "Not found"))
            return
        if lower == "skills" or lower == "skill" or lower.startswith("skill "):
            rest = (line[6:].strip() if len(line) > 5 else "") if lower != "skills" else ""
            skills = gtd_list_skills()
            if not skills:
                content.append_command_result(line, "No skills found.")
                return
            if not rest:
                numbered = "\n".join(f"  {i}. {s}" for i, s in enumerate(skills, 1))
                content.append_command_result(
                    line,
                    f"Select by number or name:\n{numbered}\n\nType: skill <number> or skill <name>"
                )
                return
            if rest.isdigit():
                idx = int(rest)
                if 1 <= idx <= len(skills):
                    rest = skills[idx - 1]
                else:
                    content.append_command_result(line, f"Invalid number. Use 1–{len(skills)}.")
                    return
            result = gtd_get_skill_content(rest)
            if result.get("ok"):
                content.append_command_result(line, result.get("text", "")[:8000])
            else:
                content.append_command_result(line, result.get("error", "Not found"))
            return
        # Souls: list available personas as numbered list
        if lower == "souls":
            from service import chat_client, ollama
            souls = chat_client.list_souls() if chat_client.use_chat_api() else ollama.list_souls()
            self._last_souls_list = souls
            if not souls:
                content.append_command_result(line, "No souls found. Add SOUL.md or souls/<name>.md (e.g. souls/writing.md).")
            else:
                numbered = "\n".join(f"  {i}. {s}" for i, s in enumerate(souls, 1))
                content.append_command_result(
                    line,
                    f"Personas (souls); shared memory:\n{numbered}\n\n[dim]Switch: soul <n> or soul <name>. Then advice <question> uses that persona.[/]",
                )
            return
        # Soul: set or show current persona (for subsequent advice without @)
        if lower == "soul" or lower.startswith("soul "):
            try:
                from service import chat_client, ollama
                rest = (line[5:].strip() if len(line) > 4 else "").strip()
                if not rest:
                    current = self._current_soul or "default (SOUL.md)"
                    content.append_command_result(line, f"Current persona: [bold]{escape_markup(current)}[/]. Use [bold]soul <number>[/] or [bold]soul <name>[/] to switch, [bold]soul default[/] to reset.")
                    return
                if rest.lower() == "default":
                    self._current_soul = None
                    content.append_command_result(line, "Persona set to [bold]default[/] (SOUL.md). [dim]advice <question>[/] will use it.")
                    return
                souls = chat_client.list_souls() if chat_client.use_chat_api() else ollama.list_souls()
                self._last_souls_list = souls or []
                if rest.isdigit():
                    n = int(rest)
                    if souls and 1 <= n <= len(souls):
                        self._current_soul = souls[n - 1]
                        content.append_command_result(line, f"Persona set to [bold]{escape_markup(self._current_soul)}[/]. [dim]advice <question> will use this until you switch.[/]")
                    else:
                        content.append_command_result(line, f"Invalid number. Type [bold]souls[/] to see 1–{len(souls) or 0}.")
                else:
                    name = rest.strip()
                    if souls and name in souls:
                        self._current_soul = name
                        content.append_command_result(line, f"Persona set to [bold]{escape_markup(self._current_soul)}[/]. [dim]advice <question> will use this until you switch.[/]")
                    else:
                        content.append_command_result(line, f"Unknown persona [bold]{escape_markup(name)}[/]. Type [bold]souls[/] to list.")
            except Exception as e:
                content.append_command_result(line, f"Soul error: {escape_markup(str(e))}")
            return
        # Advice review: list/view/mark reviewed (from advice worker; requires GTD API)
        if lower == "advice review" or lower.startswith("advice review"):
            from service import api_client
            if not api_client.use_api():
                content.append_command_result(line, "Advice review requires GTD API. Set [bold]GTD_API_URL[/] (e.g. http://127.0.0.1:8765).")
                return
            rest = line[13:].strip() if len(line) >= 13 else ""  # "advice review" = 13 chars
            if rest.startswith("done "):
                num_s = rest[5:].strip()
                if not self._last_advice_review_list:
                    content.append_command_result(line, "No advice list. Type [bold]advice review[/] first.")
                    return
                if num_s.isdigit():
                    idx = int(num_s)
                    if 1 <= idx <= len(self._last_advice_review_list):
                        result_id = self._last_advice_review_list[idx - 1].get("id", "")
                        r = api_client.api_mark_advice_reviewed(result_id)
                        if r.get("ok"):
                            content.append_command_result(line, f"Marked advice result [bold]{idx}[/] as reviewed.")
                        else:
                            content.append_command_result(line, r.get("error", "Failed to mark as reviewed."))
                    else:
                        content.append_command_result(line, f"Invalid number. Use 1–{len(self._last_advice_review_list)}.")
                else:
                    content.append_command_result(line, "Usage: advice review done <number> (e.g. advice review done 2).")
                return
            if rest.isdigit():
                idx = int(rest)
                if not self._last_advice_review_list:
                    content.append_command_result(line, "No advice list. Type [bold]advice review[/] first.")
                    return
                if 1 <= idx <= len(self._last_advice_review_list):
                    result_id = self._last_advice_review_list[idx - 1].get("id", "")
                    r = api_client.api_get_advice_result(result_id)
                    if not r.get("ok"):
                        content.append_command_result(line, r.get("error", "Could not load result."))
                        return
                    res = r.get("result") or {}
                    persona = res.get("persona", "?")
                    question = (res.get("question", "") or "").strip()
                    answer = (res.get("answer", "") or "").strip()
                    err = (res.get("error", "") or "").strip()
                    created = res.get("created_at", "")
                    out_lines = [f"[bold]Advice {idx}[/] — {persona}" + (f"  [dim]({created})[/]" if created else ""), ""]
                    if question:
                        out_lines.append("[bold]Question:[/]")
                        out_lines.append(question[:2000] + ("…" if len(question) > 2000 else ""))
                        out_lines.append("")
                    if answer:
                        out_lines.append("[bold]Answer:[/]")
                        out_lines.append(answer[:8000] + ("…" if len(answer) > 8000 else ""))
                    if err:
                        out_lines.append("")
                        out_lines.append(f"[red]Error:[/] {err[:500]}")
                    out_lines.append("")
                    out_lines.append(f"[dim]To mark as reviewed: advice review done {idx}[/]")
                    content.append_command_result(line, "\n".join(out_lines))
                else:
                    content.append_command_result(line, f"Invalid number. Use 1–{len(self._last_advice_review_list)}.")
                return
            # List unreviewed
            r = api_client.api_get_advice_results(unreviewed_only=True)
            if not r.get("ok"):
                content.append_command_result(line, r.get("error", "Failed to load advice results."))
                return
            results = r.get("results") or []
            self._last_advice_review_list = results
            if not results:
                content.append_command_result(line, "No advice results awaiting review.")
                return
            lines_out = [f"Advice awaiting review ({len(results)}):", ""]
            for i, item in enumerate(results[:50], 1):
                pid = item.get("id", "?")[:20]
                persona = item.get("persona", "?")
                preview = (item.get("preview") or "")[:120]
                if preview and len(preview) >= 120:
                    preview = preview.rstrip() + "…"
                lines_out.append(f"  {i}. [bold]{persona}[/] — {pid}")
                if preview:
                    lines_out.append(f"     {preview}")
            lines_out.append("")
            lines_out.append("[dim]advice review <n> to view · advice review done <n> to mark reviewed[/]")
            content.append_command_result(line, "\n".join(lines_out))
            return
        # Advice: ask a persona a question (advice @soul question or advice question)
        if lower == "advice":
            current = self._current_soul or "default"
            content.append_command_result(
                line,
                f"Ask a persona: [bold]advice <question>[/] (uses [bold]{escape_markup(current)}[/]) or [bold]advice @<n> <question>[/] for one-off. [bold]soul <n>[/] to switch.",
            )
            return
        if lower.startswith("advice "):
            rest = line[7:].strip()
            soul: str | None = None
            if rest.startswith("@"):
                idx = rest.find(" ")
                if idx >= 0:
                    ref = rest[1:idx].strip()
                    question = rest[idx:].strip()
                else:
                    ref = rest[1:].strip()
                    question = ""
                if ref.isdigit():
                    n = int(ref)
                    if self._last_souls_list and 1 <= n <= len(self._last_souls_list):
                        soul = self._last_souls_list[n - 1]
                    else:
                        content.append_command_result(
                            line,
                            "Invalid soul number. Type [bold]souls[/] to see the numbered list."
                            + (f" (1–{len(self._last_souls_list)})" if self._last_souls_list else ""),
                        )
                        return
                else:
                    soul = ref or None
            else:
                question = rest
                soul = self._current_soul
            if not question:
                content.append_command_result(line, "Usage: advice <question> or advice @<number|name> <question>")
                return
            from service import chat_client, ollama
            if chat_client.use_chat_api():
                content.append_command_result(line, "[dim]Asking persona (chat API)… (waiting for response)[/]")
            else:
                content.append_command_result(line, "[dim]Asking persona (Ollama)… (waiting for response)[/]")
            self._start_thinking()
            async def _run_advice() -> None:
                await self._advice_worker(question, line, soul=soul or None)
            self.run_worker(_run_advice)
            return
        # Unknown command: try chat API (Docker) or Ollama in-process (prompt sent as chat; model may use tools)
        from service import chat_client, ollama
        if chat_client.use_chat_api():
            content.append_command_result(line, "[dim]Sending to chat API… (waiting for response)[/]")
            self._start_thinking()
            async def _run_chat() -> None:
                await self._chat_worker(line)
            self.run_worker(_run_chat)
            return
        if ollama.use_ollama():
            content.append_command_result(line, "[dim]Asking Ollama (local)… (waiting for response)[/]")
            self._start_thinking()
            async def _run_ollama() -> None:
                await self._ollama_worker(line)
            self.run_worker(_run_ollama)
            return
        content.append_command_result(line, f"Unknown command. {CHAT_HINT}")

    async def _advice_worker(self, question: str, display_line: str, soul: str | None = None) -> None:
        """Ask a persona (soul) a question; shared memory. Posts OllamaResult when done.
        Uses async submit+poll when chat API is enabled (returns immediately, result when ready)."""
        import asyncio
        from service import chat_client, ollama
        loop = asyncio.get_event_loop()
        try:
            if chat_client.use_chat_api():
                rid, submit_err = await loop.run_in_executor(
                    None, lambda: chat_client.complete_async(question, soul=soul)
                )
                if rid is None:
                    self.post_message(OllamaResult(
                        line=display_line,
                        ok=False,
                        text="",
                        error=submit_err or "Failed to submit",
                        model="",
                        memory_saved=False,
                    ))
                    return
                while True:
                    status, result = await loop.run_in_executor(
                        None, lambda r=rid: chat_client.poll_complete_status(r)
                    )
                    if status in ("completed", "failed") and result is not None:
                        self.post_message(OllamaResult(
                            line=display_line,
                            ok=result.get("ok", False),
                            text=result.get("text", ""),
                            error=result.get("error"),
                            model=result.get("model", ""),
                            memory_saved=result.get("memory_saved", False),
                        ))
                        return
                    if status in ("not_found", "error"):
                        self.post_message(OllamaResult(
                            line=display_line,
                            ok=False,
                            text="",
                            error="Advice request lost or failed",
                            model="",
                            memory_saved=False,
                        ))
                        return
                    await asyncio.sleep(0.5)
            else:
                r = await loop.run_in_executor(
                    None, lambda: ollama.complete(question, soul_name=soul)
                )
                self.post_message(OllamaResult(
                    line=display_line,
                    ok=r.get("ok", False),
                    text=r.get("text", ""),
                    error=r.get("error"),
                    model=r.get("model", ""),
                    memory_saved=r.get("memory_saved", False),
                ))
        except Exception as e:
            self.post_message(OllamaResult(
                line=display_line,
                ok=False,
                text="",
                error=str(e),
                model="",
                memory_saved=False,
            ))

    async def _chat_worker(self, line: str) -> None:
        """Call chat API (e.g. in Docker); posts OllamaResult when done."""
        import asyncio
        from service import chat_client
        loop = asyncio.get_event_loop()
        r = await loop.run_in_executor(None, lambda: chat_client.complete(line))
        self.post_message(OllamaResult(
            line=line,
            ok=r["ok"],
            text=r["text"],
            error=r.get("error"),
            model=r.get("model", ""),
            memory_saved=r.get("memory_saved", False),
        ))

    async def _ollama_worker(self, line: str) -> None:
        """Run in background; posts OllamaResult when done."""
        import asyncio
        from service import ollama
        loop = asyncio.get_event_loop()
        r = await loop.run_in_executor(None, lambda: ollama.complete(line))
        self.post_message(OllamaResult(
            line=line,
            ok=r["ok"],
            text=r["text"],
            error=r.get("error"),
            model=r.get("model", ""),
            memory_saved=r.get("memory_saved", False),
        ))

    def on_ollama_result(self, msg: OllamaResult) -> None:
        """Append Ollama response (or error) to main content."""
        self._stop_thinking()
        content = self.query_one("#main-content", MainContent)
        if msg.ok:
            memory_cue = "  [dim]Saved to memory[/]" if getattr(msg, "memory_saved", False) else ""
            content.write(f"\n[dim]Model: {msg.model}[/]{memory_cue}\n\n{msg.text}\n")
        else:
            content.write(f"\n[red]Ollama error[/]: {escape_markup(msg.error or 'unknown')}\n")

    def on_what_now_refresh(self, _: WhatNowRefresh) -> None:
        self.action_refresh_what_now()

    def action_refresh_what_now(self) -> None:
        content = self.query_one("#main-content", MainContent)
        content.clear()
        content.load_what_now()

    def action_focus_content(self) -> None:
        """Focus middle panel so user can scroll with ↑↓."""
        self.query_one("#main-content", MainContent).focus()


def run_tui() -> None:
    app = GTDUnifiedApp()
    app.run()


if __name__ == "__main__":
    run_tui()
