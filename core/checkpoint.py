"""
Unfinished runs of GC Autologger: coordinate upload, bulk logging, ignore and un-ignore.

Every kind of run keeps its own state file (runs/active_<kind>_run.json), so one unfinished run of each kind can wait
at the same time and a new run of one kind never touches the others. The state lists the caches of the run, the accounts
it works for (the active account first, then the extra ones, one after another) and, per account, which caches are done.

A run ends in one of three ways:
- finished: the state is archived (runs/<id>_completed.json) and removed,
- stopped with the Stop button, or interrupted (closed app, crash): the state stays and the app offers
  "Resume / Discard" on the tab of that kind (status "stopped" / "in_progress"),
- discarded by the user.
"""

import os
import json
import time
from dataclasses import dataclass, asdict, field
from typing import Optional, List, Dict, Any, Set
from core.config import get_base_dir

KINDS = ("coords", "logging", "ignore", "unignore")
OPEN_STATUSES = ("in_progress", "stopped")
LEGACY_ACCOUNT = ""          # progress saved by a version that tracked only one account


@dataclass
class RunState:
    run_id: str
    kind: str
    all_gccodes: List[str] = field(default_factory=list)
    accounts: List[str] = field(default_factory=list)                 # run order: active account first
    completed: Dict[str, List[str]] = field(default_factory=dict)     # account -> codes that are done
    failed_items: List[Dict[str, str]] = field(default_factory=list)
    settings: Dict[str, Any] = field(default_factory=dict)            # what the run was started with
    total: int = 0
    started_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    status: str = "in_progress"          # in_progress, stopped, completed

    # ---- progress -----------------------------------------------------------------------------------
    def _account_list(self) -> List[str]:
        return self.accounts or [LEGACY_ACCOUNT]

    def done_for(self, account: str) -> Set[str]:
        done = set(self.completed.get(account, []))
        if not self.accounts or account == self.accounts[0]:
            done |= set(self.completed.get(LEGACY_ACCOUNT, []))
        return done

    def remaining_for(self, account: str) -> int:
        done = self.done_for(account)
        if self.all_gccodes:
            return len(set(self.all_gccodes) - done)
        return max(0, self.total - len(done))

    @property
    def done_count(self) -> int:
        return sum(self.total - self.remaining_for(a) for a in self._account_list())

    @property
    def total_count(self) -> int:
        return self.total * len(self._account_list())

    @property
    def unfinished(self) -> bool:
        return self.status in OPEN_STATUSES and any(self.remaining_for(a) for a in self._account_list())


class RunHandle:
    """What an operation needs from the checkpoint for ONE account: the codes already done, a way to record one, a log."""

    def __init__(self, manager: "RunCheckpointManager", kind: str, account: str):
        self.manager, self.kind, self.account = manager, kind, account

    def done(self) -> Set[str]:
        state = self.manager.load_run(self.kind)
        return state.done_for(self.account) if state else set()

    def record(self, gccode: str, ok: bool, reason: str = "") -> None:
        self.manager.record(self.kind, self.account, gccode, ok, reason)

    def log(self, message: str) -> None:
        self.manager.append_log(self.kind, message)


class RunSession:
    """One run from start (or resume) to its end; hands out a RunHandle per account."""

    def __init__(self, manager: "RunCheckpointManager", kind: str, all_gccodes: List[str], accounts: List[str],
                 settings: Optional[Dict[str, Any]] = None, resume: bool = False):
        self.manager, self.kind = manager, kind
        state = manager.load_run(kind) if resume else None
        if state is not None:
            manager.reopen(kind)
        else:
            state = manager.begin_run(kind, all_gccodes, accounts, settings or {})
        self.state = state
        self.resumed = resume and state is not None and bool(state.completed)

    @property
    def accounts(self) -> List[str]:
        return self.state.accounts

    def handle(self, account: str) -> RunHandle:
        return RunHandle(self.manager, self.kind, account)

    def remaining(self, account: str) -> int:
        state = self.manager.load_run(self.kind) or self.state
        return state.remaining_for(account)

    def end(self, keep_open: bool) -> bool:
        """Finish the run, or - when it was stopped / something is still to do - keep it for "Resume".
        Returns True when it can still be resumed."""
        if keep_open and any(self.remaining(a) for a in (self.state.accounts or [LEGACY_ACCOUNT])):
            self.manager.mark_stopped(self.kind)
            return True
        self.manager.finish_run(self.kind, "completed")
        return False


class RunCheckpointManager:
    """Reads and writes the state files of the unfinished runs."""

    def __init__(self, runs_dir: Optional[str] = None):
        if not runs_dir:
            runs_dir = os.path.join(get_base_dir(), "runs")
        self.runs_dir = runs_dir
        os.makedirs(self.runs_dir, exist_ok=True)

    def _state_file(self, kind: str) -> str:
        return os.path.join(self.runs_dir, f"active_{kind}_run.json")

    def _log_file(self, kind: str) -> str:
        return os.path.join(self.runs_dir, f"active_{kind}_run.log")

    # ---- reading ------------------------------------------------------------------------------------
    def load_run(self, kind: str) -> Optional[RunState]:
        path = self._state_file(kind)
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            completed = data.get("completed")
            if not isinstance(completed, dict):                 # file of an older version: one account, one list
                completed = {LEGACY_ACCOUNT: list(data.get("completed_gccodes", []))}
            settings = dict(data.get("settings") or {})
            if kind == "coords":                                # fields of the older coordinate state
                for key in ("file_path", "mode"):
                    if key in data:
                        settings.setdefault(key, data[key])
            elif kind == "logging":
                for key in ("log_type_key", "date_str", "log_text", "code_dates"):
                    if key in data:
                        settings.setdefault(key, data[key])
            return RunState(
                run_id=data.get("run_id", ""), kind=kind, all_gccodes=list(data.get("all_gccodes", [])),
                accounts=list(data.get("accounts", [])), completed=completed,
                failed_items=list(data.get("failed_items", [])), settings=settings,
                total=int(data.get("total", len(data.get("all_gccodes", [])))),
                started_at=data.get("started_at", 0.0), updated_at=data.get("updated_at", 0.0),
                status=data.get("status", "in_progress"))
        except Exception:
            return None

    def has_unfinished(self, kind: str) -> bool:
        state = self.load_run(kind)
        return state is not None and state.unfinished

    def read_logs(self, kind: str, max_lines: int = 150) -> List[str]:
        path = self._log_file(kind)
        if not os.path.exists(path):
            return []
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                return [line.rstrip() for line in f.readlines()][-max_lines:]
        except Exception:
            return []

    # ---- writing ------------------------------------------------------------------------------------
    def begin_run(self, kind: str, all_gccodes: List[str], accounts: List[str], settings: Dict[str, Any]) -> RunState:
        """A new run of this kind (replaces an unfinished one - the caller has asked the user before)."""
        state = RunState(run_id=f"{kind}_{int(time.time())}", kind=kind, all_gccodes=list(all_gccodes),
                         accounts=list(accounts), settings=dict(settings), total=len(all_gccodes))
        self._save(state)
        try:
            with open(self._log_file(kind), "w", encoding="utf-8") as f:
                f.write(f"--- {kind} run started at {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
        except Exception:
            pass
        return state

    def record(self, kind: str, account: str, gccode: str, ok: bool, reason: str = "") -> None:
        state = self.load_run(kind)
        if not state:
            return
        if ok:
            done = state.completed.setdefault(account, [])
            if gccode not in done:
                done.append(gccode)
        else:
            state.failed_items.append({"gccode": gccode, "reason": reason, "account": account})
        state.updated_at = time.time()
        self._save(state)

    def _set_status(self, kind: str, status: str) -> None:
        state = self.load_run(kind)
        if state:
            state.status = status
            state.updated_at = time.time()
            self._save(state)

    def mark_stopped(self, kind: str) -> None:
        self._set_status(kind, "stopped")

    def reopen(self, kind: str) -> None:
        self._set_status(kind, "in_progress")

    def finish_run(self, kind: str, status: str = "completed") -> None:
        """Archive the run and remove its active state."""
        path = self._state_file(kind)
        if not os.path.exists(path):
            return
        try:
            state = self.load_run(kind)
            if state:
                state.status = status
                state.updated_at = time.time()
                with open(os.path.join(self.runs_dir, f"{state.run_id}_{status}.json"), "w", encoding="utf-8") as f:
                    json.dump(asdict(state), f, indent=2)
            os.remove(path)
        except Exception:
            pass

    def discard_run(self, kind: str) -> None:
        for path in (self._state_file(kind), self._log_file(kind)):
            if os.path.exists(path):
                try:
                    os.remove(path)
                except Exception:
                    pass

    def append_log(self, kind: str, message: str) -> None:
        try:
            with open(self._log_file(kind), "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('[%H:%M:%S]')} {message}\n")
        except Exception:
            pass

    def _save(self, state: RunState) -> None:
        """Atomically save the state."""
        path = self._state_file(state.kind)
        tmp = f"{path}.tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(asdict(state), f, indent=2)
            os.replace(tmp, path)
        except Exception:
            pass

    def handle(self, kind: str, account: str) -> RunHandle:
        return RunHandle(self, kind, account)
