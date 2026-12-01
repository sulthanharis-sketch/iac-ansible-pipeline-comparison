#!/usr/bin/env python3

import argparse
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = ROOT / "results" / "main_experiment" / "logs"
MAX_LOG_BYTES = 5 * 1024 * 1024


def stop_process_group(proc):
    if proc.poll() is not None:
        return

    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        return

    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass

    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass

    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass


def run_command(command, timeout_sec, log_file, cwd=None, env=None):
    if not command or not isinstance(command, list):
        raise ValueError("Command harus berupa list tidak kosong.")

    if timeout_sec <= 0:
        raise ValueError("Timeout harus lebih dari 0.")

    log_file = Path(log_file).resolve()
    log_file.parent.mkdir(parents=True, exist_ok=True)

    if log_file.exists():
        raise FileExistsError(f"Log sudah ada: {log_file}")

    started = time.perf_counter()
    status = 127
    proc = None

    with log_file.open("x", encoding="utf-8") as log:
        try:
            proc = subprocess.Popen(
                command,
                cwd=cwd,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )

            try:
                status = proc.wait(timeout=timeout_sec)
            except subprocess.TimeoutExpired:
                status = 124
                stop_process_group(proc)

        except FileNotFoundError:
            status = 127
            log.write("ERROR: Executable tidak ditemukan.\n")

        except KeyboardInterrupt:
            status = 130
            if proc is not None:
                stop_process_group(proc)

        finally:
            elapsed = time.perf_counter() - started

    return round(elapsed, 3), status


def main():
    parser = argparse.ArgumentParser(
        description="Safe command runner for experiment testing"
    )

    parser.add_argument("--run-id", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--timeout", type=float, default=900)
    parser.add_argument("command", nargs=argparse.REMAINDER)

    args = parser.parse_args()

    if not (
        len(args.run_id) == 3
        and args.run_id.isdigit()
        and 1 <= int(args.run_id) <= 159
    ):
        parser.error("Run ID harus 001 sampai 159.")

    if not (
        args.label
        and all(c.isalnum() or c in "-_" for c in args.label)
    ):
        parser.error("Label hanya boleh huruf, angka, - dan _.")

    command = args.command

    if command and command[0] == "--":
        command = command[1:]

    if not command:
        parser.error("Command tidak boleh kosong.")

    log_file = (
        LOG_DIR / f"run-{args.run_id}-{args.label}.log"
    )

    try:
        duration, status = run_command(
            command=command,
            timeout_sec=args.timeout,
            log_file=log_file,
        )
    except (ValueError, FileExistsError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print("=" * 55)
    print("COMMAND RUNNER RESULT")
    print(f"RUN ID   : {args.run_id}")
    print(f"LABEL    : {args.label}")
    print(f"DURATION : {duration:.3f} seconds")
    print(f"EXIT CODE: {status}")
    print(f"LOG FILE : {log_file}")
    print("=" * 55)

    return status


if __name__ == "__main__":
    sys.exit(main())
