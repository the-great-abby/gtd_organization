#!/usr/bin/env python3
"""
GTD Wizard TUI - Text User Interface version of the GTD Wizard

A modern TUI built with Textual that provides keyboard navigation,
search/filter, and a better user experience than the traditional menu.
"""

import signal
import subprocess
import sys
import os
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime

try:
    from textual.app import App, ComposeResult
    from textual.widgets import (
        Header, Footer, Static, ListView, ListItem, Label,
        Input, Button, Tabs, Tab, DataTable, Markdown
    )
    from textual.containers import Container, Horizontal, Vertical, VerticalScroll
    from textual.binding import Binding
    from textual.message import Message
    from textual.reactive import reactive
    from textual import events
except ImportError as e:
    print("Error: textual library not installed or import failed.")
    print(f"Import error: {e}")
    print(f"Python executable: {sys.executable}")
    print(f"Python version: {sys.version}")
    print("\nInstall with: pip install textual")
    print("Or if using venv: source venv/bin/activate && pip install textual")
    sys.exit(1)


@dataclass
class MenuItem:
    """Represents a menu item in the wizard"""
    number: str
    title: str
    emoji: str
    section: str
    handler: Optional[str] = None  # Bash function or command to call


class MenuSection:
    """Represents a section of the menu"""
    def __init__(self, title: str, emoji: str = ""):
        self.title = title
        self.emoji = emoji
        self.items: List[MenuItem] = []

    def add_item(self, item: MenuItem):
        self.items.append(item)

    def __str__(self):
        return f"{self.emoji} {self.title}"


def get_time_aware_greeting(name: str) -> str:
    """Return a greeting based on time of day (morning / afternoon / evening)."""
    hour = datetime.now().hour
    if 5 <= hour < 12:
        period = "Good morning"
    elif 12 <= hour < 17:
        period = "Good afternoon"
    else:
        period = "Good evening"
    return f"{period}, {name}."


def get_user_name() -> str:
    """Get GTD user name from env or config file. Default 'there' if unset."""
    name = os.environ.get("GTD_USER_NAME", "").strip()
    if name:
        return name
    # Try .gtd_config
    for config_path in [
        Path.home() / "code" / "dotfiles" / "zsh" / ".gtd_config",
        Path.home() / "code" / "personal" / "dotfiles" / "zsh" / ".gtd_config",
        Path.home() / ".gtd_config",
    ]:
        if config_path.exists():
            try:
                with open(config_path) as f:
                    for line in f:
                        if line.strip().startswith("GTD_USER_NAME="):
                            val = line.split("=", 1)[1].strip().strip('"\'')
                            if val:
                                return val
                            break
            except Exception:
                pass
    return "there"


class GTDWizardTUI(App):
    """Main TUI application for GTD Wizard"""

    CSS = """
    Screen {
        background: $surface;
    }
    
    .view-hidden {
        display: none;
    }
    
    #home-view, #review-view, #output-view {
        width: 1fr;
        height: 1fr;
        padding: 1 2;
    }
    
    #review-view #review-title {
        text-style: bold;
        margin-bottom: 1;
    }
    
    #review-view #review-list {
        height: 1fr;
        margin: 1 0;
    }
    
    #review-view #review-hint {
        color: $text-muted;
        text-style: italic;
    }
    
    #output-view #output-content {
        height: 1fr;
        border: solid $primary 50%;
        padding: 1;
        overflow: auto;
    }
    
    #output-view #output-hint {
        margin-top: 1;
        color: $text-muted;
        text-style: italic;
    }
    
    #home-greeting {
        text-style: bold;
        color: $accent;
        margin-bottom: 1;
        height: auto;
    }
    
    #home-status {
        height: auto;
        max-height: 40%;
        margin: 1 0;
        padding: 1;
        border: solid $primary 50%;
    }
    
    #home-quick-actions {
        margin-top: 1;
        height: 1fr;
    }
    
    #home-command-hint {
        margin-top: 1;
        padding: 0 1;
        color: $text-muted;
        text-style: italic;
    }
    
    #home-mcp-hint {
        margin-top: 0;
        padding: 0 1;
        color: $text-muted;
        text-style: italic;
    }
    
    #home-suggestions-container {
        margin-top: 0;
        padding: 0 1;
        border: solid $primary 50%;
        max-height: 12;
        height: auto;
    }
    
    #home-suggestions-label {
        color: $text-muted;
        text-style: italic;
        padding: 0 1;
    }
    
    #home-suggestions-list {
        height: auto;
        max-height: 10;
    }
    
    .suggestion-item {
        padding: 0 1;
    }
    
    #home-command-input {
        margin-top: 0;
        padding: 0 1;
    }
    
    .home-action-item {
        padding: 1;
    }
    
    .home-action-item:hover {
        background: $primary 20%;
    }
    
    #menu-list {
        width: 1fr;
        height: 1fr;
    }
    
    #status-panel {
        width: 40;
        height: 1fr;
        border: solid $primary;
        padding: 1;
    }
    
    .status-title {
        text-style: bold;
        color: $accent;
        margin-bottom: 1;
    }
    
    #search-input {
        width: 1fr;
        margin: 1;
    }
    
    .menu-item {
        padding: 1;
    }
    
    .menu-item:hover {
        background: $primary 20%;
    }
    
    .section-header {
        text-style: bold;
        color: $accent;
        padding: 1;
        margin-top: 1;
    }
    
    #menu-view {
        width: 1fr;
        height: 1fr;
        layout: horizontal;
    }
    
    #main-container {
        layout: horizontal;
    }
    
    #menu-container {
        width: 2fr;
        height: 1fr;
    }
    
    #status-container {
        width: 1fr;
        height: 1fr;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Quit", priority=True),
        Binding("f", "focus_search", "Search", priority=True),
        Binding("escape", "clear_search", "Clear Search", priority=True),
        Binding("r", "refresh", "Refresh", priority=True),
        Binding("?", "help", "Help", priority=True),
        Binding("m", "switch_to_menu", "Full menu", priority=True),
        Binding("h", "switch_to_home", "Home", priority=True),
    ]

    def __init__(self):
        super().__init__()
        self.view_mode: str = "home"  # "home" | "menu"
        self._suggestions_visible: bool = False
        self.menu_items: List[MenuItem] = []
        self.menu_sections: List[MenuSection] = []
        self.filtered_items: List[MenuItem] = []
        self.current_filter: str = ""
        self.gtd_base_dir = os.environ.get("GTD_BASE_DIR", os.path.expanduser("~/Documents/gtd"))
        self.dotfiles_dir = os.path.expanduser("~/code/dotfiles")
        if not os.path.exists(self.dotfiles_dir):
            self.dotfiles_dir = os.path.expanduser("~/code/personal/dotfiles")

    def compose(self) -> ComposeResult:
        """Create child widgets for the app"""
        yield Header(show_clock=True)

        # Home view: greeting, dashboard status, quick actions, command bar
        with Container(id="home-view"):
            yield Label("", id="home-greeting")
            yield Static("Loading...", id="home-status")
            yield ListView(id="home-quick-actions")
            yield Label(
                "Commands: now · review · process · capture · checkin · runbook · chat · terminal · menu · exit",
                id="home-command-hint"
            )
            yield Label(
                "Review = TUI menu (no Choose:). Other wizards: type 'terminal' for full wizard in Terminal.app · chat = AI.",
                id="home-mcp-hint"
            )
            yield Input(
                placeholder="Type a command or Tab to show list · ↑↓ pick · Enter to run",
                id="home-command-input"
            )
            with Container(id="home-suggestions-container", classes="view-hidden"):
                yield Label("Tab to show · ↑↓ to pick · Enter to run", id="home-suggestions-label")
                yield ListView(id="home-suggestions-list")

        # Menu view: search, full menu list, status panel (hidden by default)
        with Container(id="menu-view", classes="view-hidden"):
            with VerticalScroll(id="menu-container"):
                yield Input(
                    placeholder="Search menu items... (Press 'f' to focus)",
                    id="search-input"
                )
                yield ListView(id="menu-list")
            with VerticalScroll(id="status-container"):
                with Container(id="status-panel", classes="status-panel"):
                    yield Label("📊 System Status", classes="status-title")
                    yield Static("Loading status...", id="status-content")

        # Review sub-screen: TUI-native "What would you like to review?" (no bash read)
        with Container(id="review-view", classes="view-hidden"):
            yield Label("📋 What would you like to review?", id="review-title")
            yield ListView(id="review-list")
            yield Label("↑↓ choose · Enter run · Esc back", id="review-hint")

        # Output view: show command result, then key to go back
        with Container(id="output-view", classes="view-hidden"):
            yield Static("", id="output-content")
            yield Label("Press any key or Esc to go back", id="output-hint")

        yield Footer()

    async def on_mount(self) -> None:
        """Called when app starts - show home screen first"""
        self.load_menu_structure()  # Load so menu is ready when switching
        self._update_home_greeting()
        self.refresh_home_status()
        await self._populate_home_quick_actions()
        self.view_mode = "home"
        # Focus home quick actions; menu view stays hidden
        self.query_one("#home-quick-actions", ListView).focus()

    def load_menu_structure(self):
        """Load menu structure from the bash wizard"""
        # Define menu sections based on the bash wizard structure
        sections = [
            MenuSection("⭐ FOCUS - Favorited Items", "⭐"),
            MenuSection("📥 INPUTS - Capture & Process", "📥"),
            MenuSection("🗂️ ORGANIZATION - Manage Your System", "🗂️"),
            MenuSection("🧠 SECOND BRAIN - Advanced Operations", "🧠"),
            MenuSection("📤 OUTPUTS - Reviews & Creation", "📤"),
            MenuSection("📚 LEARNING - Guides & Discovery", "📚"),
            MenuSection("🔍 ANALYSIS - Insights & Tracking", "🔍"),
            MenuSection("🛠️ TOOLS & SUPPORT", "🛠️"),
            MenuSection("⚙️ SETTINGS", "⚙️"),
            MenuSection("🔧 INFRASTRUCTURE - External Services", "🔧"),
        ]

        # Load favorited items
        focus_section = sections[0]
        try:
            favorited = self.get_favorited_items()
            for idx, item in enumerate(favorited[:5]):  # Limit to 5
                menu_num = 900 + idx
                focus_section.add_item(MenuItem(
                    number=str(menu_num),
                    title=item.get("title", "Unknown"),
                    emoji="⭐",
                    section="FOCUS",
                    handler=f"favorite_{item.get('type', 'item')}_{item.get('id', '')}"
                ))
        except Exception:
            pass

        # Core menu items (matching the bash wizard)
        inputs = sections[1]
        inputs.add_item(MenuItem("1", "Capture something to inbox", "📥", "INPUTS", "capture_wizard"))
        inputs.add_item(MenuItem("2", "Process inbox items", "📋", "INPUTS", "process_wizard"))
        inputs.add_item(MenuItem("15", "Log to daily log", "📝", "INPUTS", "daily_log_wizard"))
        inputs.add_item(MenuItem("31", "View daily log", "👁️", "INPUTS", "view_daily_log"))
        inputs.add_item(MenuItem("19", "Morning/Evening Check-In", "🌅", "INPUTS", "checkin_wizard"))

        org = sections[2]
        org.add_item(MenuItem("3", "Manage tasks", "✅", "ORGANIZATION", "task_wizard"))
        org.add_item(MenuItem("4", "Manage projects", "📁", "ORGANIZATION", "project_wizard"))
        org.add_item(MenuItem("5", "Manage areas of responsibility", "🎯", "ORGANIZATION", "area_wizard"))
        org.add_item(MenuItem("8", "Manage MOCs (Maps of Content)", "🗺️", "ORGANIZATION", "moc_wizard"))
        org.add_item(MenuItem("23", "Zettelkasten (atomic notes)", "🔗", "ORGANIZATION", "zettelkasten_wizard"))
        org.add_item(MenuItem("55", "Prioritization Review", "🎯", "ORGANIZATION", "prioritization_review"))

        brain = sections[3]
        brain.add_item(MenuItem("48", "Connect notes", "🔗", "SECOND_BRAIN", "connect_notes_wizard"))
        brain.add_item(MenuItem("49", "Converge/consolidate notes", "📊", "SECOND_BRAIN", "converge_notes_wizard"))
        brain.add_item(MenuItem("50", "Discover connections", "🔍", "SECOND_BRAIN", "discover_connections_wizard"))
        brain.add_item(MenuItem("51", "Distill (progressive summarization)", "📝", "SECOND_BRAIN", "distill_wizard"))
        brain.add_item(MenuItem("52", "Diverge (expand ideas)", "💡", "SECOND_BRAIN", "diverge_wizard"))
        brain.add_item(MenuItem("53", "Evergreen notes", "🌲", "SECOND_BRAIN", "evergreen_notes_wizard"))
        brain.add_item(MenuItem("54", "Note packets", "📦", "SECOND_BRAIN", "note_packets_wizard"))

        outputs = sections[4]
        outputs.add_item(MenuItem("6", "Review (daily/weekly/monthly)", "📊", "OUTPUTS", "review_wizard"))
        outputs.add_item(MenuItem("7", "Sync with Second Brain", "🧠", "OUTPUTS", "sync_wizard"))
        outputs.add_item(MenuItem("57", "Bidirectional Obsidian Sync", "🔄", "OUTPUTS", "bidirectional_sync_wizard"))
        outputs.add_item(MenuItem("59", "Enhanced Review System", "📊", "OUTPUTS", "enhanced_review_wizard"))
        outputs.add_item(MenuItem("62", "Review Draft Notes", "📝", "OUTPUTS", "review_drafts_wizard"))
        outputs.add_item(MenuItem("66", "Agent Skills (workflows & processes)", "🎯", "OUTPUTS", "agent_skills_wizard"))
        outputs.add_item(MenuItem("9", "Express Phase (create content)", "✍️", "OUTPUTS", "express_wizard"))
        outputs.add_item(MenuItem("10", "Use Templates", "📋", "OUTPUTS", "template_wizard"))
        outputs.add_item(MenuItem("22", "Create diagrams & mindmaps", "🎨", "OUTPUTS", "diagram_wizard"))

        learning = sections[5]
        learning.add_item(MenuItem("12", "Learn Organization System", "📚", "LEARNING", "organization_guide"))
        learning.add_item(MenuItem("13", "Learn Second Brain", "🧠", "LEARNING", "second_brain_guide"))
        learning.add_item(MenuItem("14", "Discover Life Vision", "🎯", "LEARNING", "life_vision_guide"))
        learning.add_item(MenuItem("20", "Learn Kubernetes/CKA", "☸️", "LEARNING", "kubernetes_guide"))
        learning.add_item(MenuItem("21", "Learn Greek (Language)", "🇬🇷", "LEARNING", "greek_guide"))

        analysis = sections[6]
        analysis.add_item(MenuItem("16", "Search GTD system", "🔍", "ANALYSIS", "search_wizard"))
        analysis.add_item(MenuItem("17", "System status", "📊", "ANALYSIS", "system_status"))
        analysis.add_item(MenuItem("25", "Goal Tracking & Progress", "🎯", "ANALYSIS", "goal_tracking_wizard"))
        analysis.add_item(MenuItem("26", "Energy Audit", "⚡", "ANALYSIS", "energy_audit_wizard"))
        analysis.add_item(MenuItem("30", "HealthKit & Health Data", "💪", "ANALYSIS", "healthkit_wizard"))
        analysis.add_item(MenuItem("34", "Log statistics & streaks", "📈", "ANALYSIS", "log_stats_wizard"))
        analysis.add_item(MenuItem("35", "Metric correlations", "🔗", "ANALYSIS", "metric_correlations_wizard"))
        analysis.add_item(MenuItem("36", "Pattern recognition", "🔍", "ANALYSIS", "pattern_recognition_wizard"))
        analysis.add_item(MenuItem("37", "Weekly progress report", "📊", "ANALYSIS", "weekly_progress_wizard"))
        analysis.add_item(MenuItem("38", "Second Brain metrics", "🧠", "ANALYSIS", "second_brain_metrics_wizard"))
        analysis.add_item(MenuItem("56", "Success metrics", "📊", "ANALYSIS", "success_metrics_wizard"))
        analysis.add_item(MenuItem("58", "Learning System Preferences", "📚", "ANALYSIS", "learning_preferences_wizard"))
        analysis.add_item(MenuItem("67", "Personalization Setup", "👤", "ANALYSIS", "personalization_wizard"))

        tools = sections[7]
        tools.add_item(MenuItem("11", "Get advice from personas", "🤖", "TOOLS", "advice_wizard"))
        tools.add_item(MenuItem("18", "Manage habits & recurring tasks", "🔁", "TOOLS", "habits_wizard"))
        tools.add_item(MenuItem("24", "AI Suggestions & MCP Tools", "🤖", "TOOLS", "ai_suggestions_wizard"))
        tools.add_item(MenuItem("29", "Calendar (view, sync tasks)", "📅", "TOOLS", "calendar_wizard"))
        tools.add_item(MenuItem("39", "Energy-aware scheduling", "⚡", "TOOLS", "energy_scheduling_wizard"))
        tools.add_item(MenuItem("40", "What should I do now?", "🎯", "TOOLS", "what_now_wizard"))
        tools.add_item(MenuItem("41", "Find items (advanced search)", "🔍", "TOOLS", "find_items_wizard"))
        tools.add_item(MenuItem("42", "Celebrate milestones", "🎉", "TOOLS", "celebrate_milestones_wizard"))

        settings = sections[8]
        settings.add_item(MenuItem("27", "Configuration & Setup", "⚙️", "SETTINGS", "config_wizard"))
        settings.add_item(MenuItem("28", "Gamification & Habitica", "🎮", "SETTINGS", "gamification_wizard"))
        settings.add_item(MenuItem("60", "Switch Computer Mode", "💻", "SETTINGS", "switch_mode_wizard"))
        settings.add_item(MenuItem("61", "Run Unit Tests", "🧪", "SETTINGS", "run_tests_wizard"))

        infra = sections[9]
        infra.add_item(MenuItem("63", "Database Infrastructure Wizard", "🗄️", "INFRASTRUCTURE", "database_wizard"))
        infra.add_item(MenuItem("64", "RabbitMQ Management Wizard", "🐰", "INFRASTRUCTURE", "rabbitmq_wizard"))
        infra.add_item(MenuItem("65", "Ollama Controller Configuration", "🤖", "INFRASTRUCTURE", "ollama_wizard"))

        # Flatten all items for the main list
        self.menu_sections = sections
        self.menu_items = []
        for section in sections:
            self.menu_items.extend(section.items)
        
        self.filtered_items = self.menu_items.copy()

    def get_favorited_items(self) -> List[Dict]:
        """Get favorited tasks and projects"""
        favorited = []
        try:
            cache_file = Path(self.gtd_base_dir) / ".dashboard_cache.json"
            if cache_file.exists():
                import json
                with open(cache_file) as f:
                    cache = json.load(f)
                    # Get favorited tasks
                    for task_path in cache.get("favorited_tasks", [])[:3]:
                        if task_path and os.path.exists(task_path):
                            task_id = Path(task_path).stem
                            favorited.append({
                                "type": "task",
                                "id": task_id,
                                "title": f"Task: {task_id[:30]}",
                                "path": task_path
                            })
                    # Get favorited projects
                    for project_path in cache.get("favorited_projects", [])[:2]:
                        if project_path and os.path.exists(project_path):
                            project_name = Path(project_path).name
                            favorited.append({
                                "type": "project",
                                "id": project_name,
                                "title": f"Project: {project_name}",
                                "path": project_path
                            })
        except Exception:
            pass
        return favorited

    async def update_menu_display(self):
        """Update the menu list display"""
        list_view = self.query_one("#menu-list", ListView)
        
        # Clear all existing items first (await the async clear)
        await list_view.clear()
        
        current_section = None
        for item in self.filtered_items:
            # Add section header if section changed
            if item.section != current_section:
                # Find matching section
                section = None
                for s in self.menu_sections:
                    # Check if section title contains the section name
                    if item.section in s.title or any(item.section.startswith(word) for word in s.title.split()):
                        section = s
                        break
                if section:
                    # Section headers don't need IDs (they're not selectable)
                    await list_view.append(ListItem(Label(f"\n[bold cyan]{section.emoji} {section.title}[/bold cyan]", classes="section-header")))
                current_section = item.section
            
            # Add menu item with unique ID
            display_text = f"[green]{item.number:>3})[/green] {item.emoji} {item.title}"
            await list_view.append(ListItem(Label(display_text, classes="menu-item"), id=f"item-{item.number}"))

    def _update_home_greeting(self) -> None:
        """Set time-aware greeting on home screen."""
        name = get_user_name()
        greeting = get_time_aware_greeting(name)
        try:
            label = self.query_one("#home-greeting", Label)
            label.update(f"🌅 {greeting}")
        except Exception:
            pass

    def refresh_home_status(self) -> None:
        """Refresh the home screen status (dashboard content)."""
        try:
            common = self.dotfiles_dir + "/bin/gtd-common.sh"
            core = self.dotfiles_dir + "/bin/gtd-wizard-core.sh"
            result = subprocess.run(
                [
                    "bash", "-c",
                    f"source '{common}'; source '{core}'; show_compact_dashboard 2>/dev/null || show_dashboard"
                ],
                capture_output=True,
                text=True,
                timeout=5,
                cwd=self.dotfiles_dir,
                env={**os.environ, "GTD_BASE_DIR": self.gtd_base_dir},
            )
            status_text = result.stdout or result.stderr or "Status unavailable"
        except Exception as e:
            status_text = f"Error loading status: {str(e)}"
        try:
            widget = self.query_one("#home-status", Static)
            widget.update(status_text)
        except Exception:
            pass

    async def _populate_home_quick_actions(self) -> None:
        """Populate home screen quick action list."""
        list_view = self.query_one("#home-quick-actions", ListView)
        await list_view.clear()
        actions = [
            ("home-capture", "📥 Capture something to inbox"),
            ("home-process", "📋 Process inbox"),
            ("home-now", "🎯 What should I do now?"),
            ("home-review", "📊 Review (daily/weekly)"),
            ("home-full-menu", "📂 Full menu"),
        ]
        for item_id, label_text in actions:
            item = ListItem(Label(label_text, classes="home-action-item"), id=item_id)
            await list_view.append(item)

    def refresh_status(self):
        """Refresh the status panel (menu view)"""
        try:
            # Call the bash wizard's show_dashboard function
            wizard_script = Path(self.dotfiles_dir) / "bin" / "gtd-wizard"
            if wizard_script.exists():
                result = subprocess.run(
                    ["bash", "-c", f"source {wizard_script.parent / 'gtd-common.sh'}; source {wizard_script.parent / 'gtd-wizard-core.sh'}; show_dashboard"],
                    capture_output=True,
                    text=True,
                    timeout=3,
                    cwd=self.dotfiles_dir
                )
                status_text = result.stdout
            else:
                status_text = "Status unavailable"
        except Exception as e:
            status_text = f"Error loading status: {str(e)}"
        
        try:
            status_content = self.query_one("#status-content", Static)
            status_content.update(status_text)
        except Exception:
            pass

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        """Handle list selection - home quick actions, suggestions, or menu items"""
        if not event.item or not event.item.id:
            return
        item_id = event.item.id
        # Runbook picker (runbook + Tab, then select)
        if item_id.startswith("runbook-"):
            runbook_name = item_id.replace("runbook-", "")
            self._hide_suggestions()
            try:
                self.query_one("#home-command-input", Input).value = ""
            except Exception:
                pass
            self._run_runbook_by_name(runbook_name)
            return
        # Command bar suggestions (Tab to show, Enter to run)
        if item_id.startswith("sugg-"):
            cmd = item_id.replace("sugg-", "")
            self._hide_suggestions()
            try:
                self.query_one("#home-command-input", Input).value = ""
            except Exception:
                pass
            self._run_command_action(cmd)
            return
        # Review sub-menu (TUI-native: no bash read)
        if item_id.startswith("review-"):
            self._hide_suggestions()
            try:
                self.query_one("#home-command-input", Input).value = ""
            except Exception:
                pass
            self._run_review_choice(item_id)
            return
        # Home screen quick actions
        if item_id.startswith("home-"):
            self._handle_home_action(item_id)
            return
        # Menu item (item-123)
        if item_id.startswith("item-"):
            item_num = item_id.replace("item-", "")
            self.execute_menu_item(item_num)

    def _handle_home_action(self, action_id: str) -> None:
        """Handle home screen quick action by id."""
        if action_id == "home-full-menu":
            self.action_switch_to_menu()
            return
        if action_id == "home-review":
            self.run_worker(self._show_review_submenu())
            return
        number_map = {
            "home-capture": "1",
            "home-process": "2",
            "home-now": "40",
        }
        num = number_map.get(action_id)
        if num is not None:
            self.execute_menu_item(num)

    # TUI-native Review: choices in TUI, run command via subprocess, show output in TUI (no bash read)
    REVIEW_OPTIONS = [
        ("review-1", "1) Review inbox"),
        ("review-2", "2) Review waiting items"),
        ("review-3", "3) Review projects"),
        ("review-4", "4) Review areas"),
        ("review-5", "5) Daily review"),
        ("review-6", "6) Weekly review"),
        ("review-7", "7) Review completed tasks"),
        ("review-8", "8) Review archived items"),
        ("review-9", "9) View analysis results"),
        ("review-10", "10) Enhanced Review System"),
        ("review-0", "0) Back to Main Menu"),
    ]

    async def _show_review_submenu(self) -> None:
        """Show Review sub-menu in TUI (no bash read). User picks with ↑↓ Enter."""
        try:
            list_view = self.query_one("#review-list", ListView)
            await list_view.clear()
            for choice_id, label in self.REVIEW_OPTIONS:
                item = ListItem(Label(f"  {label}", classes="home-action-item"), id=choice_id)
                await list_view.append(item)
        except Exception:
            return
        self.view_mode = "review"
        try:
            self.query_one("#home-view").add_class("view-hidden")
            self.query_one("#menu-view").add_class("view-hidden")
            self.query_one("#output-view").add_class("view-hidden")
            self.query_one("#review-view").remove_class("view-hidden")
            self.query_one("#review-list", ListView).focus()
        except Exception:
            pass

    def _run_review_choice(self, choice_id: str) -> None:
        """Run the chosen review action via subprocess; show output in TUI. review-0 = back."""
        if choice_id == "review-0":
            self._back_from_review_to_home()
            return
        bin_dir = Path(self.dotfiles_dir) / "bin"
        env = {**os.environ, "GTD_BASE_DIR": self.gtd_base_dir, "PATH": f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"}
        cmd_map = {
            "review-1": [str(bin_dir / "gtd-process")],
            "review-2": [str(bin_dir / "gtd-task"), "list", "--waiting"],
            "review-3": [str(bin_dir / "gtd-project"), "list"],
            "review-4": [str(bin_dir / "gtd-area"), "list"],
            "review-5": [str(bin_dir / "gtd-review"), "daily"],
            "review-6": [str(bin_dir / "gtd-review"), "weekly"],
            "review-7": [str(bin_dir / "gtd-task"), "list", "--completed"],
            "review-8": [str(bin_dir / "gtd-task"), "list", "--archived"],
            "review-9": ["bash", "-c", f"cd '{self.dotfiles_dir}'; export GTD_BASE_DIR='{self.gtd_base_dir}'; source '{bin_dir}/gtd-common.sh' 2>/dev/null; source '{bin_dir}/gtd-wizard-outputs.sh' 2>/dev/null; view_analysis_results"],
            "review-10": ["bash", "-c", f"cd '{self.dotfiles_dir}'; export GTD_BASE_DIR='{self.gtd_base_dir}'; source '{bin_dir}/gtd-common.sh' 2>/dev/null; source '{bin_dir}/gtd-wizard-enhanced-review.sh' 2>/dev/null; enhanced_review_wizard"],
        }
        args = cmd_map.get(choice_id)
        if not args:
            return
        try:
            result = subprocess.run(
                args,
                cwd=self.dotfiles_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=60,
            )
            out = (result.stdout or "").strip()
            err = (result.stderr or "").strip()
            combined = f"{out}\n{err}".strip() if err else out
            if not combined:
                combined = "(No output)"
        except subprocess.TimeoutExpired:
            combined = "Command timed out (60s). For long/interactive flows, type 'terminal' to open in Terminal.app."
        except Exception as e:
            combined = f"Error: {e}"
        self._show_output_and_switch(combined)

    def _show_output_and_switch(self, text: str) -> None:
        """Show text in output view and switch to it."""
        try:
            self.query_one("#output-content", Static).update(text)
        except Exception:
            pass
        self.view_mode = "output"
        try:
            self.query_one("#home-view").add_class("view-hidden")
            self.query_one("#menu-view").add_class("view-hidden")
            self.query_one("#review-view").add_class("view-hidden")
            self.query_one("#output-view").remove_class("view-hidden")
        except Exception:
            pass

    def action_back_from_output(self) -> None:
        """Leave output view and return to home."""
        self.view_mode = "home"
        try:
            self.query_one("#output-view").add_class("view-hidden")
            self.query_one("#review-view").add_class("view-hidden")
            self.query_one("#menu-view").add_class("view-hidden")
            self.query_one("#home-view").remove_class("view-hidden")
            self.refresh_home_status()
            self.query_one("#home-quick-actions", ListView).focus()
        except Exception:
            pass

    def _back_from_review_to_home(self) -> None:
        """Leave review view and return to home."""
        self.view_mode = "home"
        try:
            self.query_one("#review-view").add_class("view-hidden")
            self.query_one("#output-view").add_class("view-hidden")
            self.query_one("#menu-view").add_class("view-hidden")
            self.query_one("#home-view").remove_class("view-hidden")
            self.query_one("#home-quick-actions", ListView).focus()
        except Exception:
            pass

    # Commands available for completion in the home command bar
    HOME_COMMANDS = ("now", "review", "process", "capture", "checkin", "runbook", "chat", "terminal", "menu", "exit")

    def _get_matching_commands(self, partial: str) -> List[str]:
        """Return list of commands matching partial (or all if empty)."""
        s = partial.strip().lower()
        if not s:
            return list(self.HOME_COMMANDS)
        return [c for c in self.HOME_COMMANDS if c.startswith(s)]

    def _complete_home_command(self, partial: str) -> Optional[str]:
        """Return tab completion for command bar: single match or common prefix."""
        s = partial.strip().lower()
        if not s:
            return "now"  # default first suggestion
        matches = [c for c in self.HOME_COMMANDS if c.startswith(s)]
        if not matches:
            return None
        if len(matches) == 1:
            return matches[0]
        # multiple matches: return common prefix
        prefix = matches[0]
        for m in matches[1:]:
            while not m.startswith(prefix) and prefix:
                prefix = prefix[:-1]
        return prefix if prefix else None

    async def _show_suggestions(self, partial: str) -> None:
        """Show suggestions list (all commands or those matching partial)."""
        commands = self._get_matching_commands(partial)
        if not commands:
            return
        try:
            container = self.query_one("#home-suggestions-container", Container)
            list_view = self.query_one("#home-suggestions-list", ListView)
            await list_view.clear()
            for cmd in commands:
                item = ListItem(Label(cmd, classes="suggestion-item"), id=f"sugg-{cmd}")
                await list_view.append(item)
            container.remove_class("view-hidden")
            self._suggestions_visible = True
            list_view.focus()
        except Exception:
            pass

    def _hide_suggestions(self) -> None:
        """Hide suggestions list and refocus input."""
        self._suggestions_visible = False
        try:
            container = self.query_one("#home-suggestions-container", Container)
            container.add_class("view-hidden")
            self.query_one("#home-command-input", Input).focus()
            # Restore default hint label
            try:
                self.query_one("#home-suggestions-label", Label).update(
                    "Tab to show · ↑↓ to pick · Enter to run"
                )
            except Exception:
                pass
        except Exception:
            pass

    def _get_runbook_names(self) -> List[str]:
        """Return sorted list of runbook names (from gtd-runbook list-names)."""
        runbook_bin = Path(self.dotfiles_dir) / "bin" / "gtd-runbook"
        if not runbook_bin.exists():
            return []
        try:
            result = subprocess.run(
                [str(runbook_bin), "list-names"],
                capture_output=True,
                text=True,
                timeout=10,
                cwd=self.dotfiles_dir,
                env={**os.environ, "GTD_BASE_DIR": self.gtd_base_dir, "PATH": f"{self.dotfiles_dir}/bin{os.pathsep}{os.environ.get('PATH', '')}"},
            )
            if result.returncode != 0:
                return []
            names = [line.strip() for line in result.stdout.splitlines() if line.strip()]
            return sorted(names)
        except Exception:
            return []

    async def _show_runbook_picker(self) -> None:
        """Show numbered list of runbooks to select from (runbook + Tab)."""
        names = self._get_runbook_names()
        if not names:
            self.notify("No runbooks found (gtd-runbook list-names)", title="Runbooks", timeout=3)
            return
        try:
            container = self.query_one("#home-suggestions-container", Container)
            list_view = self.query_one("#home-suggestions-list", ListView)
            label = self.query_one("#home-suggestions-label", Label)
            label.update("Select runbook (↑↓ then Enter to run):")
            await list_view.clear()
            for idx, name in enumerate(names, 1):
                item = ListItem(
                    Label(f"  {idx}. {name}", classes="suggestion-item"),
                    id=f"runbook-{name}",
                )
                await list_view.append(item)
            container.remove_class("view-hidden")
            self._suggestions_visible = True
            list_view.focus()
        except Exception as e:
            self.notify(f"Error: {str(e)}", severity="error")

    def _parse_home_command(self, raw: str) -> Optional[str]:
        """Parse command bar input; return action key or None for unknown."""
        s = raw.strip().lower()
        if not s:
            return ""
        if s in ("now", "what now", "what should i do", "what should i do?"):
            return "now"
        if s in ("review",):
            return "review"
        if s in ("process", "inbox", "process inbox"):
            return "process"
        if s in ("capture",) or s.startswith("capture "):
            return "capture"
        if s in ("menu", "m", "full menu", "fullmenu"):
            return "menu"
        if s in ("exit", "quit", "q"):
            return "exit"
        if s in ("checkin", "check-in", "morning", "evening"):
            return "checkin"
        if s in ("runbook", "runbooks", "run book"):
            return "runbook"
        if s in ("chat",):
            return "chat"
        return None

    def on_key(self, event: events.Key) -> None:
        """Handle Tab (show/complete suggestions), Escape; and output-view back."""
        if self.view_mode == "output":
            if event.key in ("escape", "enter", "q", " "):
                event.prevent_default()
                event.stop()
                self.action_back_from_output()
            return
        if self.view_mode == "review":
            if event.key == "escape":
                event.prevent_default()
                event.stop()
                self._back_from_review_to_home()
            return
        if self.view_mode != "home":
            return
        # Escape: hide suggestions and refocus input
        if event.key == "escape":
            if self._suggestions_visible:
                event.prevent_default()
                event.stop()
                self._hide_suggestions()
            return
        # Tab: show suggestions list or complete in input
        if event.key != "tab":
            return
        try:
            inp = self.query_one("#home-command-input", Input)
            suggestions_list = self.query_one("#home-suggestions-list", ListView)
            if suggestions_list.has_focus:
                # Let Tab move within the list; don't steal it
                return
            if not inp.has_focus:
                return
        except Exception:
            return
        event.prevent_default()
        event.stop()
        partial = (inp.value or "").strip().lower()
        # runbook + Tab → show numbered runbook picker
        if partial == "runbook":
            self.run_worker(self._show_runbook_picker())
            return
        matches = self._get_matching_commands(partial)
        if not matches and partial:
            self.notify("No matching command", title="Tab", timeout=1)
            return
        if len(matches) == 1 and matches[0] != partial:
            inp.value = matches[0]
            return
        # Empty input or multiple matches: show interactive suggestions list
        self.run_worker(self._show_suggestions(partial))

    def _run_command_action(self, action: Optional[str]) -> None:
        """Run a parsed command action (used by input submit and suggestions selection)."""
        if action == "menu":
            self.action_switch_to_menu()
            return
        if action == "now":
            self.execute_menu_item("40")
            return
        if action == "review":
            self.run_worker(self._show_review_submenu())
            return
        if action == "process":
            self.execute_menu_item("2")
            return
        if action == "capture":
            self.execute_menu_item("1")
            return
        if action == "checkin":
            self.execute_menu_item("19")
            return
        if action == "runbook":
            self._run_runbook_launcher()
            return
        if action == "chat":
            self._run_chat()
            return
        if action == "terminal":
            self._open_full_wizard_in_terminal_app()
            return
        if action == "exit":
            self.exit()
            return
        if action == "":
            try:
                self.query_one("#home-quick-actions", ListView).focus()
            except Exception:
                pass
            return
        self.notify(
            "Try: now, review, process, capture, checkin, runbook, chat, terminal, menu, exit (or Tab to see list)",
            title="Command",
            timeout=3,
        )

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Handle command bar Enter (home view)."""
        if event.input.id != "home-command-input" or self.view_mode != "home":
            return
        raw = event.input.value or ""
        event.input.value = ""
        action = self._parse_home_command(raw)
        self._run_command_action(action)
        if action is None:
            try:
                event.input.focus()
            except Exception:
                pass

    def execute_menu_item(self, item_number: str):
        """Execute the selected menu item"""
        item = next((i for i in self.menu_items if i.number == item_number), None)
        if not item:
            return
        
        # Exit if item is 0
        if item_number == "0":
            self.exit()
            return
        
        # Map item numbers to bash wizard functions
        # This matches the case statement in gtd-wizard-core.sh
        function_map = {
            "1": "capture_wizard",
            "2": "process_wizard",
            "3": "task_wizard",
            "4": "project_wizard",
            "5": "area_wizard",
            "6": "review_wizard",
            "7": "sync_wizard",
            "8": "moc_wizard",
            "9": "express_wizard",
            "10": "template_wizard",
            "11": "advice_wizard",
            "12": "tips_wizard",
            "13": "learn_second_brain_wizard",
            "14": "life_vision_wizard",
            "15": "log_wizard",
            "16": "search_wizard",
            "17": "status_wizard",
            "18": "habit_wizard",
            "19": "checkin_wizard",
            "20": "k8s_wizard",
            "21": "greek_wizard",
            "22": "diagram_wizard",
            "23": "zettelkasten_wizard",
            "24": "ai_suggestions_wizard",
            "25": "goal_tracking_wizard",
            "26": "energy_audit_wizard",
            "27": "config_wizard",
            "28": "gamification_wizard",
            "29": "calendar_wizard",
            "30": "healthkit_wizard",
            # "31": handled specially - calls gtd-log directly
            "34": "log_stats_wizard",
            "35": "metric_correlations_wizard",
            "36": "pattern_recognition_wizard",
            "37": "weekly_progress_wizard",
            "38": "brain_metrics_wizard",
            "39": "energy_schedule_wizard",
            "40": "now_wizard",
            "41": "find_wizard",
            "42": "milestone_wizard",
            "48": "brain_connect_wizard",
            "49": "brain_converge_wizard",
            "50": "brain_discover_wizard",
            "51": "brain_distill_wizard",
            "52": "brain_diverge_wizard",
            "53": "brain_evergreen_wizard",
            "54": "brain_packet_wizard",
            "55": "prioritization_wizard",
            "56": "success_metrics_wizard",
            "57": "bidirectional_sync_wizard",
            "58": "preferences_learning_wizard",
            "59": "enhanced_review_wizard",
            "60": "computer_mode_wizard",
            "61": "test_execution_wizard",
            "62": "review_drafts_wizard",
            "63": "external_database_wizard",
            "64": "external_rabbitmq_wizard",
            "65": "external_ollama_controller_wizard",
            "66": "skills_wizard",
            "67": "personalization_wizard",
        }
        
        # Handle special cases that don't use functions
        if item_number == "31":
            # View daily log - calls gtd-log directly
            self.execute_special_command("31", "gtd-log today")
            return
        
        function_name = function_map.get(item_number)
        
        if not function_name:
            # Handle favorited items (900+)
            if item_number.startswith("90"):
                self.notify("Favorited items require special handling", title="GTD Wizard")
                return
            self.notify(f"Handler not found for item {item_number}", severity="error")
            return

    def _python_exe(self) -> str:
        """Return current Python executable, safe for use in double-quoted bash (e.g. exec)."""
        exe = sys.executable
        return exe.replace("\\", "\\\\").replace('"', '\\"')

    def _run_with_terminal_handoff(self, script_path: str) -> int:
        """
        Run a bash script in a subprocess and give it the terminal foreground
        so it receives keyboard input (Choose:, Press Enter, etc.).
        TUI stays in memory; when the script exits we get the terminal back.
        Returns the script's exit code.
        Only safe when we're the session leader (e.g. run directly in terminal);
        when run from make/shell we can't tcsetpgrp back, so caller must use execv.
        """
        if not sys.stdin.isatty():
            return -1
        # Only session leader can give terminal back; else we'd leave TUI in background (SIGTTIN).
        if os.getsid(0) != os.getpid():
            return -1
        try:
            tty_fd = os.open("/dev/tty", os.O_RDWR)
        except OSError:
            return -1
        parent_pgrp = os.getpgrp()
        sigttou_old = signal.signal(signal.SIGTTOU, signal.SIG_IGN)

        def give_child_foreground():
            os.setpgrp()
            try:
                os.tcsetpgrp(tty_fd, os.getpgrp())
            except OSError:
                pass

        try:
            p = subprocess.Popen(
                ["/bin/bash", script_path],
                stdin=sys.stdin,
                stdout=sys.stdout,
                stderr=sys.stderr,
                preexec_fn=give_child_foreground,
            )
            p.wait()
            ret = p.returncode
        finally:
            try:
                os.tcsetpgrp(tty_fd, parent_pgrp)
            except OSError:
                pass
            signal.signal(signal.SIGTTOU, sigttou_old)
            try:
                os.close(tty_fd)
            except OSError:
                pass
        return ret if ret is not None else -1

    def _open_full_wizard_in_terminal_app(self) -> None:
        """Open the full gtd-wizard in Terminal.app so Choose: and Enter work. TUI stays in Cursor."""
        if sys.platform != "darwin":
            self.notify("Opening in Terminal.app is only supported on macOS.", severity="error")
            return
        wizard_script = Path(self.dotfiles_dir) / "bin" / "gtd-wizard"
        if not wizard_script.exists():
            self.notify("gtd-wizard not found", severity="error")
            return
        try:
            import tempfile
            temp_script = tempfile.NamedTemporaryFile(mode='w', suffix='.command', delete=False)
            temp_script.write(f"""#!/bin/bash
set -e
cd "{self.dotfiles_dir}"
export GTD_BASE_DIR="{self.gtd_base_dir}"
export PATH="{self.dotfiles_dir}/bin:$PATH"

"{wizard_script}"

echo ""
echo "Press Enter to close this window..."
read
""")
            temp_script.close()
            os.chmod(temp_script.name, 0o755)
            subprocess.run(
                ["open", "-a", "Terminal.app", os.path.abspath(temp_script.name)],
                cwd=self.dotfiles_dir,
                timeout=5,
            )
            self.notify("Opening full wizard in Terminal.app — use it for Choose: and Enter.", title="GTD", timeout=3)
        except Exception as e:
            self.notify(f"Could not open Terminal.app: {e}", severity="error")

    def _run_chat(self) -> None:
        """Run gtd chat (Claude Ask TUI with Life OS persona; MCP tools & skills)."""
        chat_script = Path(self.dotfiles_dir) / "bin" / "claude-ask-tui"
        tui_script = Path(self.dotfiles_dir) / "bin" / "gtd-wizard-tui.py"
        if not chat_script.exists():
            self.notify("claude-ask-tui not found", severity="error")
            return
        try:
            import tempfile
            temp_script = tempfile.NamedTemporaryFile(mode='w', suffix='.sh', delete=False)
            temp_script.write(f"""#!/bin/bash
set -e
cd "{self.dotfiles_dir}"
export GTD_BASE_DIR="{self.gtd_base_dir}"
export PATH="{self.dotfiles_dir}/bin:$PATH"

"{chat_script}" --persona life_os

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "Returning to TUI..."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
sleep 1
exec "{self._python_exe()}" "{tui_script}"
""")
            temp_script.close()
            os.chmod(temp_script.name, 0o755)
            self.notify("Opening chat (MCP & skills)…", title="GTD", timeout=1)
            os.execv("/bin/bash", ["/bin/bash", temp_script.name])
        except Exception as e:
            self.notify(f"Error: {str(e)}", severity="error")

    def _run_runbook_launcher(self) -> None:
        """Run gtd-runbook (list runbooks in terminal), then return to TUI."""
        self._run_runbook_by_name(None)  # None = list only, no specific runbook

    def _run_runbook_by_name(self, runbook_name: Optional[str]) -> None:
        """Run gtd-runbook (list if name is None, else run that runbook), then return to TUI."""
        runbook_bin = Path(self.dotfiles_dir) / "bin" / "gtd-runbook"
        if not runbook_bin.exists():
            self.notify("gtd-runbook not found", severity="error")
            return
        tui_script = Path(self.dotfiles_dir) / "bin" / "gtd-wizard-tui.py"
        runbook_args = [str(runbook_bin)] if runbook_name is None else [str(runbook_bin), runbook_name]
        runbook_args_repr = repr(runbook_args)
        try:
            import tempfile
            temp_script = tempfile.NamedTemporaryFile(
                mode='w', suffix='.py', delete=False, encoding='utf-8'
            )
            temp_script.write(f'''#!/usr/bin/env python3
import os
import subprocess
import sys

os.chdir("{self.dotfiles_dir}")
os.environ["GTD_BASE_DIR"] = "{self.gtd_base_dir}"
os.environ["GTD_TUI_CHILD"] = "1"
os.environ["PATH"] = "{self.dotfiles_dir}/bin" + os.pathsep + os.environ.get("PATH", "")

subprocess.run({runbook_args_repr}, cwd="{self.dotfiles_dir}", env=os.environ)

print()
print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
print("Returning to TUI...")
print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
print("Press Enter to return to TUI...", flush=True)
try:
    with open("/dev/tty", "r") as tty:
        tty.readline()
except Exception:
    input()
os.execv(sys.executable, [sys.executable, "{tui_script}"])
''')
            temp_script.close()
            os.chmod(temp_script.name, 0o755)
            msg = f"Launching runbook: {runbook_name}…" if runbook_name else "Launching runbook launcher…"
            self.notify(msg, title="GTD", timeout=1)
            os.execv(sys.executable, [sys.executable, temp_script.name])
        except Exception as e:
            self.notify(f"Error: {str(e)}", severity="error")

    def execute_special_command(self, item_number: str, command: str):
        """Execute a special command that doesn't use a wizard function"""
        try:
            wizard_script = Path(self.dotfiles_dir) / "bin" / "gtd-wizard"
            tui_script = Path(self.dotfiles_dir) / "bin" / "gtd-wizard-tui.py"
            
            if not wizard_script.exists():
                self.notify("Wizard script not found", severity="error")
                return
            
            import tempfile
            temp_script = tempfile.NamedTemporaryFile(mode='w', suffix='.sh', delete=False)
            temp_script.write(f"""#!/bin/bash
set -e
cd "{self.dotfiles_dir}"
export GTD_BASE_DIR="{self.gtd_base_dir}"
export GTD_TUI_CHILD=1

source bin/gtd-common.sh 2>/dev/null || true
if command -v gtd-gamify-award &>/dev/null; then
    gtd-gamify-award "wizard_productive" "" "Used wizard: View Daily Log" 2>/dev/null || true
fi

{command}

echo ""
gtd_quick_pause 2>/dev/null || sleep 2
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "Returning to TUI..."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
sleep 1
exec "{self._python_exe()}" "{tui_script}"
""")
            temp_script.close()
            os.chmod(temp_script.name, 0o755)
            self.notify("Launching command...", title="GTD Wizard", timeout=1)
            os.execv("/bin/bash", ["/bin/bash", temp_script.name])
        except Exception as e:
            self.notify(f"Error: {str(e)}", severity="error")
    
    def execute_menu_item(self, item_number: str):
        """Execute the selected menu item"""
        item = next((i for i in self.menu_items if i.number == item_number), None)
        if not item:
            return
        
        # Exit if item is 0
        if item_number == "0":
            self.exit()
            return
        
        # Map item numbers to bash wizard functions
        # This matches the case statement in gtd-wizard-core.sh
        function_map = {
            "1": "capture_wizard",
            "2": "process_wizard",
            "3": "task_wizard",
            "4": "project_wizard",
            "5": "area_wizard",
            "6": "review_wizard",
            "7": "sync_wizard",
            "8": "moc_wizard",
            "9": "express_wizard",
            "10": "template_wizard",
            "11": "advice_wizard",
            "12": "tips_wizard",
            "13": "learn_second_brain_wizard",
            "14": "life_vision_wizard",
            "15": "log_wizard",
            "16": "search_wizard",
            "17": "status_wizard",
            "18": "habit_wizard",
            "19": "checkin_wizard",
            "20": "k8s_wizard",
            "21": "greek_wizard",
            "22": "diagram_wizard",
            "23": "zettelkasten_wizard",
            "24": "ai_suggestions_wizard",
            "25": "goal_tracking_wizard",
            "26": "energy_audit_wizard",
            "27": "config_wizard",
            "28": "gamification_wizard",
            "29": "calendar_wizard",
            "30": "healthkit_wizard",
            # "31": handled specially - calls gtd-log directly
            "34": "log_stats_wizard",
            "35": "metric_correlations_wizard",
            "36": "pattern_recognition_wizard",
            "37": "weekly_progress_wizard",
            "38": "brain_metrics_wizard",
            "39": "energy_schedule_wizard",
            "40": "now_wizard",
            "41": "find_wizard",
            "42": "milestone_wizard",
            "48": "brain_connect_wizard",
            "49": "brain_converge_wizard",
            "50": "brain_discover_wizard",
            "51": "brain_distill_wizard",
            "52": "brain_diverge_wizard",
            "53": "brain_evergreen_wizard",
            "54": "brain_packet_wizard",
            "55": "prioritization_wizard",
            "56": "success_metrics_wizard",
            "57": "bidirectional_sync_wizard",
            "58": "preferences_learning_wizard",
            "59": "enhanced_review_wizard",
            "60": "computer_mode_wizard",
            "61": "test_execution_wizard",
            "62": "review_drafts_wizard",
            "63": "external_database_wizard",
            "64": "external_rabbitmq_wizard",
            "65": "external_ollama_controller_wizard",
            "66": "skills_wizard",
            "67": "personalization_wizard",
        }
        
        # Handle special cases that don't use functions
        if item_number == "31":
            # View daily log - calls gtd-log directly
            self.execute_special_command("31", """if command -v gtd-log &>/dev/null; then
  gtd-log today
elif [[ -f "$HOME/code/dotfiles/bin/gtd-log" ]]; then
  "$HOME/code/dotfiles/bin/gtd-log" today
elif [[ -f "$HOME/code/personal/dotfiles/bin/gtd-log" ]]; then
  "$HOME/code/personal/dotfiles/bin/gtd-log" today
else
  echo "Error: gtd-log command not found"
  exit 1
fi""")
            return
        
        function_name = function_map.get(item_number)
        
        if not function_name:
            # Handle favorited items (900+)
            if item_number.startswith("90"):
                self.notify("Favorited items require special handling", title="GTD Wizard")
                return
            self.notify(f"Handler not found for item {item_number}", severity="error")
            return
        
        # Execute the bash function.
        # Prefer terminal handoff (subprocess + tcsetpgrp): wizard gets foreground,
        # receives "Choose:" and Enter; TUI stays in memory and gets terminal back when done.
        # Fallback: execv to bash, then restart TUI when done (no handoff).
        try:
            wizard_script = Path(self.dotfiles_dir) / "bin" / "gtd-wizard"
            tui_script = Path(self.dotfiles_dir) / "bin" / "gtd-wizard-tui.py"
            
            if not wizard_script.exists():
                self.notify("Wizard script not found", severity="error")
                return
            
            import tempfile
            # Handoff only when we're session leader (e.g. python gtd-wizard-tui.py);
            # when run from make gtd-tui we're not, so use execv to avoid SIGTTIN/suspend.
            use_handoff = sys.stdin.isatty() and (os.getsid(0) == os.getpid())
            tui_child_line = "" if use_handoff else "export GTD_TUI_CHILD=1\n\n"
            if use_handoff:
                script_tail = f'''
# Restore cooked mode so read/Choose work (handoff gives us the terminal)
stty sane 2>/dev/null || true

# Execute the function
{function_name}

# Done - TUI will get terminal back
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "Returning to TUI..."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
sleep 1
'''
            else:
                script_tail = f'''
# Execute the function
{function_name}

# After completion, automatically restart TUI
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "Returning to TUI..."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
sleep 1

# Restart the TUI
exec "{self._python_exe()}" "{tui_script}"
'''
            temp_script = tempfile.NamedTemporaryFile(mode='w', suffix='.sh', delete=False)
            temp_script.write(f"""#!/bin/bash
set -e
cd "{self.dotfiles_dir}"
export GTD_BASE_DIR="{self.gtd_base_dir}"
{tui_child_line}# Source all wizard scripts (matching gtd-wizard sourcing order)
source bin/gtd-common.sh 2>/dev/null || true
source bin/gtd-guides.sh 2>/dev/null || true
source bin/gtd-wizard-core.sh 2>/dev/null || true
source bin/gtd-select-helper.sh 2>/dev/null || true
source bin/gtd-wizard-inputs.sh 2>/dev/null || true
source bin/gtd-wizard-org.sh 2>/dev/null || true
source bin/gtd-wizard-brain.sh 2>/dev/null || true
source bin/gtd-wizard-outputs.sh 2>/dev/null || true
source bin/gtd-wizard-analysis.sh 2>/dev/null || true
source bin/gtd-wizard-tools.sh 2>/dev/null || true
source bin/gtd-wizard-preferences.sh 2>/dev/null || true
source bin/gtd-wizard-enhanced-review.sh 2>/dev/null || true
source bin/gtd-wizard-personalization.sh 2>/dev/null || true
# Note: gtd-wizard-claude-integration.sh is optional and may not exist
source bin/gtd-wizard-claude-integration.sh 2>/dev/null || true

# Define wrapper functions (like gtd-wizard does)
# These ensure functions are available even if aliases fail
show_breadcrumb() {{
  gtd_show_breadcrumb "$@"
}}

push_menu() {{
  gtd_push_menu "$@"
}}

pop_menu() {{
  gtd_pop_menu "$@"
}}

# Guide function wrappers (aliases don't work in subshells)
show_areas_guide() {{ gtd_show_areas_guide "$@"; }}
show_projects_guide() {{ gtd_show_projects_guide "$@"; }}
show_tasks_guide() {{ gtd_show_tasks_guide "$@"; }}
show_express_guide() {{ gtd_show_express_guide "$@"; }}
show_moc_guide() {{ gtd_show_moc_guide "$@"; }}
show_templates_guide() {{ gtd_show_templates_guide "$@"; }}
show_zettelkasten_guide() {{ gtd_show_zettelkasten_guide "$@"; }}
show_checkin_guide() {{ gtd_show_checkin_guide "$@"; }}
show_organization_guide() {{ gtd_show_organization_guide "$@"; }}
show_review_guide() {{ gtd_show_review_guide "$@"; }}
show_capture_guide() {{ gtd_show_capture_guide "$@"; }}
show_oncall_guide() {{ gtd_show_oncall_guide "$@"; }}
show_process_guide() {{ gtd_show_process_guide "$@"; }}
show_sync_guide() {{ gtd_show_sync_guide "$@"; }}
show_advice_guide() {{ gtd_show_advice_guide "$@"; }}
show_daily_log_guide() {{ gtd_show_daily_log_guide "$@"; }}
show_search_guide() {{ gtd_show_search_guide "$@"; }}
show_status_guide() {{ gtd_show_status_guide "$@"; }}
show_config_guide() {{ gtd_show_config_guide "$@"; }}
show_second_brain_learning_guide() {{ gtd_show_second_brain_learning_guide "$@"; }}
show_life_vision_guide() {{ gtd_show_life_vision_guide "$@"; }}
show_diagram_guide() {{ gtd_show_diagram_guide "$@"; }}
show_habits_guide() {{ gtd_show_habits_guide "$@"; }}
show_learning_guide() {{ gtd_show_learning_guide "$@"; }}
show_ai_suggestions_guide() {{ gtd_show_ai_suggestions_guide "$@"; }}
show_goal_tracking_guide() {{ gtd_show_goal_tracking_guide "$@"; }}
show_energy_audit_guide() {{ gtd_show_energy_audit_guide "$@"; }}
show_gamification_guide() {{ gtd_show_gamification_guide "$@"; }}
show_healthkit_guide() {{ gtd_show_healthkit_guide "$@"; }}
show_calendar_guide() {{ gtd_show_calendar_guide "$@"; }}
show_mood_tracking_guide() {{ gtd_show_mood_tracking_guide "$@"; }}
show_metric_correlations_guide() {{ gtd_show_metric_correlations_guide "$@"; }}
show_pattern_recognition_guide() {{ gtd_show_pattern_recognition_guide "$@"; }}
show_energy_schedule_guide() {{ gtd_show_energy_schedule_guide "$@"; }}
show_note_packets_guide() {{ gtd_show_note_packets_guide "$@"; }}
show_connect_notes_guide() {{ gtd_show_connect_notes_guide "$@"; }}
show_converge_notes_guide() {{ gtd_show_converge_notes_guide "$@"; }}
show_discover_connections_guide() {{ gtd_show_discover_connections_guide "$@"; }}
show_distill_guide() {{ gtd_show_distill_guide "$@"; }}
show_diverge_guide() {{ gtd_show_diverge_guide "$@"; }}
show_evergreen_notes_guide() {{ gtd_show_evergreen_notes_guide "$@"; }}
""" + script_tail)
            temp_script.close()
            os.chmod(temp_script.name, 0o755)
            self.notify(f"Launching: {item.title}", title="GTD Wizard", timeout=1)
            if use_handoff:
                self._run_with_terminal_handoff(temp_script.name)
                # Optionally refresh home/status when we get terminal back
                try:
                    self.refresh_home_status()
                except Exception:
                    pass
            else:
                os.execv("/bin/bash", ["/bin/bash", temp_script.name])
        except Exception as e:
            self.notify(f"Error executing {item.title}: {str(e)}", severity="error")

    def on_input_changed(self, event: Input.Changed) -> None:
        """Handle search input changes"""
        self.current_filter = event.value.lower()
        self.filter_menu()

    def filter_menu(self):
        """Filter menu items based on search"""
        if not self.current_filter:
            self.filtered_items = self.menu_items.copy()
        else:
            self.filtered_items = [
                item for item in self.menu_items
                if self.current_filter in item.title.lower() or
                   self.current_filter in item.number or
                   self.current_filter in item.emoji
            ]
        # Schedule the async update after refresh
        self.call_after_refresh(self._do_update_menu_display)
    
    async def _do_update_menu_display(self):
        """Internal async wrapper for update_menu_display"""
        await self.update_menu_display()

    def action_focus_search(self):
        """Focus the search input (menu view only)"""
        if self.view_mode != "menu":
            return
        self.query_one("#search-input", Input).focus()

    def action_clear_search(self):
        """Clear the search (menu view only)"""
        if self.view_mode != "menu":
            return
        search_input = self.query_one("#search-input", Input)
        search_input.value = ""
        self.current_filter = ""
        self.filter_menu()
        self.query_one("#menu-list", ListView).focus()

    def action_switch_to_menu(self) -> None:
        """Switch from home to full menu view."""
        self.view_mode = "menu"
        try:
            self.query_one("#home-view").add_class("view-hidden")
            self.query_one("#menu-view").remove_class("view-hidden")
        except Exception:
            pass
        self.refresh_status()
        self.run_worker(self._finish_switch_to_menu())

    async def _finish_switch_to_menu(self) -> None:
        await self.update_menu_display()
        try:
            self.query_one("#menu-list", ListView).focus()
        except Exception:
            pass

    def action_switch_to_home(self) -> None:
        """Switch from menu/review/output to home view."""
        self.view_mode = "home"
        try:
            self.query_one("#menu-view").add_class("view-hidden")
            self.query_one("#review-view").add_class("view-hidden")
            self.query_one("#output-view").add_class("view-hidden")
            self.query_one("#home-view").remove_class("view-hidden")
        except Exception:
            pass
        self._update_home_greeting()
        self.refresh_home_status()
        try:
            self.query_one("#home-quick-actions", ListView).focus()
        except Exception:
            pass

    def action_refresh(self):
        """Refresh the current view (home or menu)"""
        if self.view_mode == "home":
            self._update_home_greeting()
            self.refresh_home_status()
        else:
            self.refresh_status()
            self.load_menu_structure()
            self.filter_menu()
        self.notify("Refreshed", title="GTD Wizard")

    def action_help(self):
        """Show help"""
        help_text = """
[bold]GTD Wizard TUI - Keyboard Shortcuts[/bold]

[cyan]Views:[/cyan]
  h       - Home (today + quick actions)
  m       - Full menu

[cyan]Navigation:[/cyan]
  ↑/↓     - Navigate list
  Enter   - Select item / run command
  Tab     - Show command list (in command bar); ↑↓ pick, Enter to run
  q       - Quit
  f       - Focus search (menu only)
  Esc     - Clear search (menu only)
  r       - Refresh current view
  ?       - Show this help

[cyan]Search:[/cyan]
  In full menu: type to filter items
        """
        self.notify(help_text, title="Help", timeout=10)

    def action_quit(self):
        """Quit the application"""
        self.exit()


def main():
    """Main entry point"""
    app = GTDWizardTUI()
    app.run()


if __name__ == "__main__":
    main()
