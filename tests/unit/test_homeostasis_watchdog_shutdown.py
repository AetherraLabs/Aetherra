"""Real watchdog thread/loop settlement, including lifecycle races and failures."""

# Standard library imports
import asyncio
import logging
import threading
from types import SimpleNamespace

# Third party imports
import pytest

# Aetherra imports
from Aetherra.homeostasis import homeostasis_integration as integration


class Owner:
    running = True


@pytest.fixture
def watchdog():
    owner = Owner()
    watchdog = integration.HomeostasisWatchdog(owner)
    yield watchdog
    watchdog.stop()
    assert not (watchdog.thread and watchdog.thread.is_alive())


def snapshot(watchdog):
    ready = threading.Event()
    tasks = []

    def collect():
        tasks.extend(asyncio.all_tasks())
        ready.set()

    watchdog.loop.call_soon_threadsafe(collect)
    assert ready.wait(2)
    return tasks


@pytest.mark.parametrize("boundary", ["sleep", "check", "retry"])
def test_stop_settles_pending_await(watchdog, boundary, caplog):
    entered = threading.Event()
    finalized = threading.Event()

    async def checks(owner):
        entered.set()
        if boundary == "retry":
            raise ValueError("synthetic health failure")
        if boundary == "check":
            try:
                await asyncio.Future()
            finally:
                await asyncio.sleep(0)
                finalized.set()

    watchdog._perform_watchdog_checks = checks
    watchdog.start()
    assert entered.wait(2)
    tasks = snapshot(watchdog)
    assert tasks
    assert all(not task.done() for task in tasks)
    watchdog.stop()
    assert all(task.done() for task in tasks), "Loop closed over unfinished tasks"
    if boundary == "check":
        assert finalized.is_set(), "Async cleanup never completed"
    assert watchdog.loop.is_closed()
    assert not watchdog.thread.is_alive()
    assert not watchdog.running
    assert "Fatal watchdog" not in caplog.text


def test_stop_during_loop_creation_then_restart(watchdog, monkeypatch, caplog):
    entered = threading.Event()
    release = threading.Event()
    make_loop = asyncio.new_event_loop
    first = True

    def delayed_loop():
        nonlocal first
        if first:
            first = False
            entered.set()
            assert release.wait(2)
        return make_loop()

    monkeypatch.setattr(integration.asyncio, "new_event_loop", delayed_loop)
    watchdog.start()
    assert entered.wait(2)
    stopper = threading.Thread(target=watchdog.stop)
    stopper.start()
    # stop closes run intent even before an event loop is published.
    for _ in range(200):
        if not watchdog.running:
            break
        threading.Event().wait(0.005)
    assert not watchdog.running
    release.set()
    stopper.join(2)
    assert not stopper.is_alive()
    assert not watchdog.thread.is_alive()
    old_loop = watchdog.loop
    checked = threading.Event()

    async def checks(owner):
        checked.set()

    watchdog._perform_watchdog_checks = checks
    watchdog.start()
    assert checked.wait(2)
    tasks = snapshot(watchdog)
    watchdog.stop()
    watchdog.stop()
    assert all(task.done() for task in tasks)
    assert watchdog.loop is not old_loop
    assert old_loop.is_closed()
    assert "Fatal watchdog" not in caplog.text


def test_owned_child_cleanup_finishes_before_loop_close(watchdog):
    entered = threading.Event()
    finalized = threading.Event()

    async def child():
        entered.set()
        try:
            await asyncio.Future()
        finally:
            await asyncio.sleep(0)
            finalized.set()

    async def checks(owner):
        asyncio.create_task(child())

    watchdog._perform_watchdog_checks = checks
    watchdog.start()
    assert entered.wait(2)
    tasks = snapshot(watchdog)
    watchdog.stop()
    assert len(tasks) == 2
    assert all(task.done() for task in tasks)
    assert finalized.is_set()


def test_stop_from_watchdog_thread_requests_settlement_without_self_join(
    watchdog, caplog
):
    entered = threading.Event()

    async def checks(owner):
        watchdog.stop()
        entered.set()

    watchdog._perform_watchdog_checks = checks
    watchdog.start()
    assert entered.wait(2), "Self-stop raised before returning"
    watchdog.thread.join(2)
    assert not watchdog.thread.is_alive()
    assert "cannot join current thread" not in caplog.text
    assert "Fatal watchdog" not in caplog.text


def test_timeout_keeps_thread_owned_and_rejects_restart(watchdog, caplog):
    entered = threading.Event()
    cancelled = threading.Event()
    release = None

    async def checks(owner):
        nonlocal release
        release = asyncio.Event()
        entered.set()
        try:
            await asyncio.Future()
        except asyncio.CancelledError:
            cancelled.set()
            await release.wait()

    watchdog._perform_watchdog_checks = checks
    watchdog.shutdown_timeout = 0.05
    watchdog.start()
    assert entered.wait(2)
    thread = watchdog.thread
    try:
        with caplog.at_level(logging.INFO):
            assert watchdog.stop() is False
        assert cancelled.wait(2)
        assert thread.is_alive()
        assert not watchdog.loop.is_closed()
        assert "shutdown timed out" in caplog.text
        assert "watchdog stopped" not in caplog.text
        with pytest.raises(RuntimeError, match="still stopping"):
            watchdog.start()
        assert watchdog.thread is thread
    finally:
        if watchdog.loop.is_running():
            watchdog.loop.call_soon_threadsafe(release.set)
        thread.join(2)
    assert not thread.is_alive()
    assert watchdog.stop() is True


def test_orchestrator_retains_unsettled_watchdog_and_retries(monkeypatch, caplog):
    owner = object.__new__(integration.HomeostasisOrchestrator)
    owner.running = True
    owner.controller = owner.supervisor = owner.dlq_monitor = None
    owner.scheduler_integration = False
    results = iter([False, True])
    watchdog = SimpleNamespace(stop=lambda: next(results))
    owner.watchdog = watchdog
    cleaned = []

    async def cleanup():
        cleaned.append(True)

    monkeypatch.setattr(owner, "_stop_background_tasks", cleanup)
    monkeypatch.setattr(owner, "_stop_components", cleanup)
    with caplog.at_level(logging.INFO):
        asyncio.run(owner.stop())
    assert owner.watchdog is watchdog
    assert len(cleaned) == 2
    assert "system stopped successfully" not in caplog.text
    asyncio.run(owner.stop())
    assert owner.watchdog is None


def test_consumed_cancellation_does_not_start_another_sleep(watchdog):
    entered = threading.Event()
    completed = threading.Event()

    async def checks(owner):
        entered.set()
        try:
            await asyncio.Future()
        except asyncio.CancelledError:
            completed.set()

    watchdog._perform_watchdog_checks = checks
    watchdog.start()
    assert entered.wait(2)
    assert watchdog.stop() is True
    assert completed.is_set()
    assert not watchdog.thread.is_alive()


def test_executor_work_stays_owned_until_released(watchdog):
    entered = threading.Event()
    release = threading.Event()

    def work():
        entered.set()
        assert release.wait(3)

    async def checks(owner):
        await asyncio.to_thread(work)

    watchdog._perform_watchdog_checks = checks
    watchdog.shutdown_timeout = 0.05
    watchdog.start()
    assert entered.wait(2)
    thread = watchdog.thread
    try:
        assert watchdog.stop() is False
        assert thread.is_alive()
        assert not watchdog.loop.is_closed()
    finally:
        release.set()
        thread.join(2)
    assert not thread.is_alive()
    assert watchdog.stop() is True


def test_restart_does_not_replace_unsettled_watchdog():
    owner = object.__new__(integration.HomeostasisOrchestrator)
    attempts = []
    owner.watchdog = SimpleNamespace(
        stop=lambda: False, start=lambda: attempts.append(True)
    )
    asyncio.run(owner._restart_watchdog())
    assert not attempts
