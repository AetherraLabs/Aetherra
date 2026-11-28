"""Capture watchdog task settlement on the normal full-launch P0 probe.

Synthetic profiles and offline generation only; automated SIGINT is not a
physical keyboard check. Frames contain locations, never locals or messages.
"""

from __future__ import annotations

# Standard library imports
import asyncio
import json
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Aetherra imports
from tools import inspect_runtime_evidence_p0 as probe  # noqa: E402


def frames(task):
    result = []
    coroutine = task.get_coro()
    for _ in range(20):
        frame = getattr(coroutine, "cr_frame", None)
        if frame is None:
            break
        result.append(
            {
                "function": frame.f_code.co_qualname,
                "file": Path(frame.f_code.co_filename).name,
                "line": frame.f_lineno,
            }
        )
        coroutine = getattr(coroutine, "cr_await", None)
    return result


original_worker = probe.worker
original_run_profile = probe.run_profile


def worker(profile, port):
    # Aetherra imports
    from Aetherra.homeostasis.homeostasis_integration import HomeostasisWatchdog

    original_stop = HomeostasisWatchdog.stop

    def observed_stop(self):
        ready = threading.Event()
        tasks = []
        before = []

        def snapshot():
            tasks.extend(asyncio.all_tasks())
            before.extend({"name": t.get_name(), "frames": frames(t)} for t in tasks)
            ready.set()

        if self.loop and self.loop.is_running():
            self.loop.call_soon_threadsafe(snapshot)
            ready.wait(timeout=2)
        settled = original_stop(self)
        record = {
            "snapshot_completed": ready.is_set(),
            "before": before,
            "after": [
                {"name": t.get_name(), "done": t.done(), "cancelled": t.cancelled()}
                for t in tasks
            ],
            "thread_alive": bool(self.thread and self.thread.is_alive()),
            "loop_closed": bool(self.loop and self.loop.is_closed()),
            "remaining_tasks": len(asyncio.all_tasks(self.loop)) if self.loop else None,
        }
        with (profile / "watchdog-shutdown.jsonl").open(
            "a", encoding="utf-8"
        ) as stream:
            stream.write(json.dumps(record, sort_keys=True) + "\n")
        return settled

    HomeostasisWatchdog.stop = observed_stop
    return original_worker(profile, port)


def run_profile(output, name, enabled):
    receipt = original_run_profile(output, name, enabled)
    profile = output / name
    trace = profile / "watchdog-shutdown.jsonl"
    records = (
        [json.loads(line) for line in trace.read_text().splitlines()]
        if trace.exists()
        else []
    )
    receipt["watchdog_settled"] = bool(records) and all(
        row["snapshot_completed"]
        and row["before"]
        and all(task["done"] for task in row["after"])
        and not row["thread_alive"]
        and row["loop_closed"]
        and row["remaining_tasks"] == 0
        for row in records
    )
    log = (profile / "runtime.log").read_text(encoding="utf-8")
    receipt["watchdog_errors"] = sum(
        log.count(text)
        for text in (
            "Fatal watchdog",
            "Watchdog shutdown timed out",
            "Task was destroyed",
            "Homeostasis shutdown incomplete",
        )
    )
    receipt["completed_cleanly"] &= (
        receipt["watchdog_settled"] and receipt["watchdog_errors"] == 0
    )
    probe.smoke.write_json(profile / "receipt.json", receipt)
    return receipt


def main():
    probe.run_profile = run_profile
    probe.worker = worker
    probe.__file__ = __file__
    return probe.main()


if __name__ == "__main__":
    raise SystemExit(main())
