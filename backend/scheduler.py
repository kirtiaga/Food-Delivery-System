"""Run Saver expiry and authentication cleanup as a standalone worker.

Start one worker with: python -m backend.scheduler
Use --once to run every maintenance task once.
"""

import argparse
import logging
import signal
import threading
import time
from collections.abc import Callable

CLOSE_COMMAND = "close-expired-saver-trips"
CLEANUP_COMMANDS = ("purge-expired-revoked-jwts", "purge-expired-auth-rate-limits")
DEFAULT_INTERVAL_SECONDS = 30
DEFAULT_CLEANUP_SECONDS = 3600

logger = logging.getLogger(__name__)


def run_tasks(app, *, cleanup: bool) -> bool:
    """Run maintenance commands independently so one failure does not stop the others."""
    from .app import commands
    from .app.extensions import db

    tasks = [
        (
            CLOSE_COMMAND,
            commands.close_expired_saver_trips,
            "Closed {} expired Saver trip(s).",
        )
    ]
    if cleanup:
        tasks.extend(
            [
                (
                    CLEANUP_COMMANDS[0],
                    commands.purge_expired_revoked_jwts,
                    "Purged {} expired JWT revocation records.",
                ),
                (
                    CLEANUP_COMMANDS[1],
                    commands.purge_expired_auth_rate_limits,
                    "Purged {} expired authentication rate-limit row(s).",
                ),
            ]
        )
    success = True
    for command, task, message in tasks:
        try:
            with app.app_context():
                try:
                    count = task()
                except Exception:
                    db.session.rollback()
                    raise
        except Exception:
            logger.exception("Maintenance command %s failed.", command)
            success = False
            continue
        logger.info("%s", message.format(count))
    return success


def run_scheduler(
    app,
    stop: threading.Event,
    *,
    interval: int = DEFAULT_INTERVAL_SECONDS,
    cleanup_interval: int = DEFAULT_CLEANUP_SECONDS,
    clock: Callable[[], float] = time.monotonic,
) -> None:
    next_cleanup = clock()
    while not stop.is_set():
        started = clock()
        cleanup = started >= next_cleanup
        success = run_tasks(app, cleanup=cleanup)
        if cleanup and success:
            next_cleanup = started + cleanup_interval
        elif cleanup:
            # Retry failed cleanup on a later cycle without repeating it every few seconds.
            next_cleanup = started + min(cleanup_interval, 300)
        elapsed = clock() - started
        stop.wait(max(0, interval - elapsed))


def positive_seconds(value: str) -> int:
    try:
        seconds = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("Enter a positive whole number of seconds.") from error
    if seconds <= 0:
        raise argparse.ArgumentTypeError("Enter a positive whole number of seconds.")
    return seconds


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="Run all maintenance tasks once.")
    parser.add_argument(
        "--interval",
        type=positive_seconds,
        default=DEFAULT_INTERVAL_SECONDS,
        help="Seconds between Saver expiry checks (default: 30).",
    )
    parser.add_argument(
        "--cleanup-interval",
        type=positive_seconds,
        default=DEFAULT_CLEANUP_SECONDS,
        help="Seconds between authentication cleanup runs (default: 3600).",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    from pathlib import Path

    from dotenv import load_dotenv

    # Match Flask CLI behavior: existing environment variables take precedence.
    load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)

    from .app import create_app

    app = create_app()
    if args.once:
        return 0 if run_tasks(app, cleanup=True) else 1

    stop = threading.Event()

    def request_stop(_signum, _frame):
        stop.set()

    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)
    run_scheduler(
        app,
        stop,
        interval=args.interval,
        cleanup_interval=args.cleanup_interval,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
