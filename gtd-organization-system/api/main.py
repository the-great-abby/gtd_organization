"""
GTD Organization System API

HTTP API for capture, what_now, inbox, runbooks, daily log, tasks, projects.
Clients (TUI, MCP, chat) call this instead of wrapping bin scripts directly.
"""
import logging
import sys

from fastapi import FastAPI, HTTPException

logger = logging.getLogger(__name__)
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from gtd_api import (
    capture as gtd_capture,
    what_now,
    dashboard,
    list_inbox,
    process_inbox,
    process_inbox_flow_next,
    get_review_steps,
    daily_log,
    list_daily_logs,
    add_daily_log_entry,
    search_daily_logs,
    daily_logs_recent,
    process_daily_log_for_tasks,
    list_tasks,
    add_task,
    complete_task,
    update_task,
    view_task,
    list_projects,
    create_project,
    view_project,
    add_project_task,
    archive_project,
    run_review,
    search_gtd_system,
    search_semantic,
    system_status,
    list_workers,
    restart_worker,
    list_areas,
    create_area,
    view_area,
    list_goals,
    create_goal,
    update_goal_progress,
    checkin_steps,
    checkin_suggestions,
    list_learn_topics,
    get_learn_lesson,
    list_runbooks,
    list_skills,
    get_runbook,
    get_skill,
    parse_runbook_steps,
    debug_data_dirs,
    list_directory,
    read_file_content,
    get_advice_results,
    get_advice_result,
    mark_advice_reviewed,
)

app = FastAPI(
    title="GTD Organization System API",
    description="Single API for capture, what now, inbox, runbooks, daily log, tasks, projects.",
    version="0.1.0",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class CaptureBody(BaseModel):
    description: str


# --- Core GTD ---
@app.post("/capture")
def api_capture(body: CaptureBody):
    r = gtd_capture(body.description)
    if not r["ok"]:
        raise HTTPException(status_code=400, detail=r.get("error", "Capture failed"))
    return r


@app.get("/what_now")
def api_what_now():
    r = what_now()
    if not r["ok"]:
        raise HTTPException(status_code=500, detail=r.get("error", "what_now failed"))
    return r


@app.get("/dashboard")
def api_dashboard():
    r = dashboard()
    if not r["ok"]:
        err = r.get("error") or "dashboard failed"
        logger.warning("GET /dashboard failed: %s", err)
        print(f"[dashboard] error: {err}", file=sys.stderr, flush=True)
        raise HTTPException(status_code=500, detail=err)
    return r


@app.get("/inbox")
def api_inbox():
    return list_inbox()


class ProcessInboxBody(BaseModel):
    """Action to take on an inbox item. Extra fields vary by action."""
    action: str  # delete, reference, someday, complete, project, task
    project: str | None = None
    project_name: str | None = None
    next_action: str | None = None
    context: str | None = None
    energy: str | None = None
    priority: str | None = None


@app.post("/inbox/{item_id}/process")
def api_process_inbox(item_id: str, body: ProcessInboxBody):
    """Process inbox item. item_id: 1-based index or filename. Actions: delete, reference, someday, complete, project, task."""
    params = {}
    if body.project:
        params["project"] = body.project
    if body.project_name:
        params["project_name"] = body.project_name
    if body.next_action:
        params["next_action"] = body.next_action
    if body.context:
        params["context"] = body.context
    if body.energy:
        params["energy"] = body.energy
    if body.priority:
        params["priority"] = body.priority
    r = process_inbox(item_id, body.action, **params)
    if not r["ok"]:
        raise HTTPException(status_code=400, detail=r.get("error", "Process failed"))
    return r


@app.get("/inbox/process/next")
def api_process_inbox_flow_next():
    """Get next inbox item to process and the process-inbox flow steps. For runbooks and process-inbox flow."""
    r = process_inbox_flow_next()
    if not r["ok"]:
        raise HTTPException(status_code=500, detail=r.get("error"))
    return r


@app.get("/review/steps")
def api_review_steps(review_type: str = "daily"):
    """Guided review steps. review_type: inbox, daily, weekly."""
    r = get_review_steps(review_type)
    if not r["ok"]:
        raise HTTPException(status_code=400, detail=r.get("error", "Unknown type"))
    return r


# --- Daily log, tasks, projects (for runbook step actions) ---
@app.get("/daily_log")
def api_daily_log(date: str = "today"):
    r = daily_log(date=date)
    if not r["ok"]:
        raise HTTPException(status_code=500, detail=r.get("error"))
    return r


@app.get("/daily_logs")
def api_list_daily_logs():
    """List available daily log dates (YYYY-MM-DD), newest first. Use GET /daily_log?date=YYYY-MM-DD to read one."""
    r = list_daily_logs()
    if not r["ok"]:
        raise HTTPException(status_code=500, detail=r.get("error"))
    return r


class AddDailyLogEntryBody(BaseModel):
    entry: str
    date: str = "today"


@app.post("/daily_log")
def api_add_daily_log_entry(body: AddDailyLogEntryBody):
    """Append a timestamped entry to the daily log. date: 'today' or YYYY-MM-DD."""
    r = add_daily_log_entry(body.entry, body.date)
    if not r["ok"]:
        raise HTTPException(status_code=400, detail=r.get("error"))
    return r


@app.get("/daily_logs/search")
def api_search_daily_logs(q: str, limit: int = 20):
    """Search daily log files for pattern. Returns list of {date, snippet}."""
    r = search_daily_logs(q, limit=limit)
    if not r["ok"]:
        raise HTTPException(status_code=400, detail=r.get("error"))
    return r


@app.get("/daily_logs/recent")
def api_daily_logs_recent(limit_entries: int = 10, limit_files: int = 5):
    """Recent timestamped entries from the most recent daily log files."""
    r = daily_logs_recent(limit_entries=limit_entries, limit_files=limit_files)
    if not r["ok"]:
        raise HTTPException(status_code=500, detail=r.get("error"))
    return r


class ProcessDailyLogBody(BaseModel):
    date: str = "today"
    mode: str = "review"  # "review" | "create_high_confidence"


@app.post("/daily_log/process")
def api_process_daily_log(body: ProcessDailyLogBody):
    """Process daily log with AI: extract task suggestions; optionally create high-confidence tasks.
    mode: review (suggestions only) or create_high_confidence (create tasks for high-confidence suggestions).
    """
    if body.mode not in ("review", "create_high_confidence"):
        raise HTTPException(status_code=400, detail="mode must be review or create_high_confidence")
    r = process_daily_log_for_tasks(date=body.date, mode=body.mode)
    if not r.get("ok"):
        raise HTTPException(status_code=500, detail=r.get("error", "Processing failed"))
    return r


@app.get("/tasks")
def api_tasks(status: str = "active"):
    r = list_tasks(status=status)
    if not r["ok"]:
        raise HTTPException(status_code=500, detail=r.get("error"))
    return r


class AddTaskBody(BaseModel):
    description: str
    context: str = ""
    project: str = ""
    energy: str = ""
    priority: str = ""


@app.post("/tasks")
def api_add_task(body: AddTaskBody):
    r = add_task(body.description, body.context, body.project, body.energy, body.priority)
    if not r["ok"]:
        raise HTTPException(status_code=400, detail=r.get("error"))
    return r


@app.post("/tasks/{task_id}/complete")
def api_complete_task(task_id: str):
    r = complete_task(task_id)
    if not r["ok"]:
        raise HTTPException(status_code=400, detail=r.get("error"))
    return r


class UpdateTaskBody(BaseModel):
    pass  # optional fields later; update is mostly interactive


@app.post("/tasks/{task_id}/update")
def api_update_task(task_id: str, body: UpdateTaskBody):
    r = update_task(task_id)
    if not r["ok"]:
        raise HTTPException(status_code=400, detail=r.get("error"))
    return r


@app.get("/tasks/{task_id}")
def api_view_task(task_id: str):
    r = view_task(task_id)
    if not r["ok"]:
        raise HTTPException(status_code=404, detail=r.get("error"))
    return r


@app.get("/projects")
def api_projects(status: str = "active"):
    r = list_projects(status=status)
    if not r["ok"]:
        raise HTTPException(status_code=500, detail=r.get("error"))
    return r


class CreateProjectBody(BaseModel):
    name: str


@app.post("/projects")
def api_create_project(body: CreateProjectBody):
    r = create_project(body.name)
    if not r["ok"]:
        raise HTTPException(status_code=400, detail=r.get("error"))
    return r


@app.get("/projects/{name}")
def api_view_project(name: str):
    r = view_project(name)
    if not r["ok"]:
        raise HTTPException(status_code=404, detail=r.get("error"))
    return r


class AddProjectTaskBody(BaseModel):
    description: str


@app.post("/projects/{name}/tasks")
def api_add_project_task(name: str, body: AddProjectTaskBody):
    r = add_project_task(name, body.description)
    if not r["ok"]:
        raise HTTPException(status_code=400, detail=r.get("error"))
    return r


@app.post("/projects/{name}/archive")
def api_archive_project(name: str):
    r = archive_project(name)
    if not r["ok"]:
        raise HTTPException(status_code=400, detail=r.get("error"))
    return r


# --- Areas ---
@app.get("/areas")
def api_areas():
    r = list_areas()
    if not r["ok"]:
        raise HTTPException(status_code=500, detail=r.get("error"))
    return r


class CreateAreaBody(BaseModel):
    name: str
    description: str = ""


@app.post("/areas")
def api_create_area(body: CreateAreaBody):
    r = create_area(body.name, body.description)
    if not r["ok"]:
        raise HTTPException(status_code=400, detail=r.get("error"))
    return r


@app.get("/areas/{name}")
def api_view_area(name: str):
    r = view_area(name)
    if not r["ok"]:
        raise HTTPException(status_code=404, detail=r.get("error"))
    return r


# --- Goals ---
@app.get("/goals")
def api_goals(status: str = "active"):
    r = list_goals(status=status)
    if not r["ok"]:
        raise HTTPException(status_code=500, detail=r.get("error"))
    return r


class CreateGoalBody(BaseModel):
    name: str
    deadline: str = ""
    area: str = ""
    description: str = ""


@app.post("/goals")
def api_create_goal(body: CreateGoalBody):
    r = create_goal(body.name, body.deadline, body.area, body.description)
    if not r["ok"]:
        raise HTTPException(status_code=400, detail=r.get("error"))
    return r


class GoalProgressBody(BaseModel):
    progress: int  # 0-100
    note: str = ""


@app.post("/goals/{name}/progress")
def api_goal_progress(name: str, body: GoalProgressBody):
    r = update_goal_progress(name, body.progress, body.note)
    if not r["ok"]:
        raise HTTPException(status_code=400, detail=r.get("error"))
    return r


# --- Check-in (morning/evening) ---
@app.get("/checkin/steps")
def api_checkin_steps(checkin_type: str = "morning"):
    r = checkin_steps(checkin_type)
    if not r["ok"]:
        raise HTTPException(status_code=500, detail=r.get("error"))
    return r


@app.get("/checkin/suggestions")
def api_checkin_suggestions(checkin_type: str = "morning", date: str = "today"):
    r = checkin_suggestions(checkin_type, date)
    if not r["ok"]:
        raise HTTPException(status_code=500, detail=r.get("error"))
    return r


# --- Learn (topics + lesson metadata) ---
@app.get("/learn/topics")
def api_learn_topics():
    r = list_learn_topics()
    if not r["ok"]:
        raise HTTPException(status_code=500, detail=r.get("error"))
    return r


@app.get("/learn/topic/{topic}")
def api_learn_topic(topic: str):
    r = get_learn_lesson(topic)
    if not r["ok"]:
        raise HTTPException(status_code=404, detail=r.get("error"))
    return r


# --- Run review, search, status, workers ---
class RunReviewBody(BaseModel):
    type: str = "daily"  # daily | weekly


@app.post("/review/run")
def api_run_review(body: RunReviewBody):
    """Run gtd-review daily or weekly. Returns script output (may be long if interactive)."""
    r = run_review(body.type)
    if not r["ok"]:
        raise HTTPException(status_code=400, detail=r.get("error"))
    return r


@app.get("/search")
def api_search_gtd(q: str, scope: str = "all", limit: int = 50):
    """Search GTD system (keyword/grep). scope: all|inbox|tasks|projects|areas|reference|someday."""
    r = search_gtd_system(q, scope=scope, limit=limit)
    if not r["ok"]:
        raise HTTPException(status_code=400, detail=r.get("error"))
    return r


@app.get("/search/semantic")
def api_search_semantic(q: str, content_type: str | None = None, limit: int = 10, threshold: float = 0.7):
    """Search GTD system by semantic similarity (vector DB). content_type: optional filter (e.g. daily_logs, tasks, projects)."""
    r = search_semantic(q, content_type=content_type, limit=limit, threshold=threshold)
    if not r["ok"]:
        raise HTTPException(status_code=503 if "not available" in str(r.get("error", "")).lower() else 400, detail=r.get("error"))
    return r


@app.get("/status")
def api_system_status():
    """Aggregate counts: inbox_count, projects_count, tasks_count, daily_log_entries_today."""
    r = system_status()
    if not r["ok"]:
        raise HTTPException(status_code=500, detail=r.get("error"))
    return r


@app.get("/workers")
def api_list_workers():
    """List background workers (names and status output from make worker-status)."""
    return list_workers()


@app.post("/workers/{name}/restart")
def api_restart_worker(name: str):
    """Restart a background worker. name: deep|vector|task-org|brain-sync|advice. Only works when API runs in same env as workers."""
    r = restart_worker(name)
    if not r["ok"]:
        raise HTTPException(status_code=400, detail=r.get("error"))
    return r


# --- Runbooks & skills ---
@app.get("/runbooks")
def api_runbooks():
    return {"runbooks": list_runbooks()}


@app.get("/runbooks/{name}")
def api_runbook(name: str):
    r = get_runbook(name)
    if not r["ok"]:
        raise HTTPException(status_code=404, detail=r.get("error"))
    return r


@app.get("/runbooks/{name}/steps")
def api_runbook_steps(name: str):
    r = get_runbook(name)
    if not r["ok"]:
        raise HTTPException(status_code=404, detail=r.get("error"))
    steps = parse_runbook_steps(r["text"])
    return {"name": name, "steps": steps}


@app.get("/skills")
def api_skills():
    return {"skills": list_skills()}


@app.get("/skills/{name}")
def api_skill(name: str):
    r = get_skill(name)
    if not r["ok"]:
        raise HTTPException(status_code=404, detail=r.get("error"))
    return r


@app.get("/health")
def health():
    return {"status": "ok"}


# --- Debug: data dirs, list dir, view file (paths under GTD_BASE_DIR, SECOND_BRAIN_DIR, DAILY_LOGS_DIR) ---
@app.get("/debug/data_dirs")
def api_debug_data_dirs():
    """List data dirs the API sees and whether each exists. Use to confirm mounts."""
    return debug_data_dirs()


@app.get("/debug/ls")
def api_debug_ls(path: str):
    """List directory under a data dir (e.g. /gtd-data, /daily-logs)."""
    r = list_directory(path)
    if not r.get("ok"):
        raise HTTPException(status_code=400, detail=r.get("error", "List failed"))
    return r


@app.get("/debug/file")
def api_debug_file(path: str):
    """Return file contents. Path must be under a data dir."""
    r = read_file_content(path)
    if not r.get("ok"):
        raise HTTPException(status_code=400, detail=r.get("error", "Read failed"))
    return r


# --- Advice results (from advice worker; same data as web wizard Advice Review) ---
@app.get("/advice-results")
def api_advice_results(unreviewed_only: bool = False):
    """List advice results (completed/error). unreviewed_only: only those not yet reviewed."""
    try:
        r = get_advice_results(unreviewed_only=unreviewed_only)
        return {"results": r.get("results", []), "count": r.get("count", 0)}
    except Exception as e:
        logger.warning("GET /advice-results failed: %s", e, exc_info=True)
        return {"results": [], "count": 0}


@app.get("/advice-results/{result_id}")
def api_advice_result(result_id: str):
    """Get one advice result by id (full answer)."""
    r = get_advice_result(result_id)
    if not r.get("ok"):
        raise HTTPException(status_code=404, detail=r.get("error", "Not found"))
    return r.get("result")


@app.post("/advice-results/{result_id}/review")
def api_mark_advice_reviewed(result_id: str):
    """Mark an advice result as reviewed."""
    r = mark_advice_reviewed(result_id)
    if not r.get("ok"):
        raise HTTPException(status_code=404, detail=r.get("error", "Not found"))
    return {"success": True, "message": "Advice result marked as reviewed"}
