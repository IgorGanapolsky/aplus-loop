#!/usr/bin/env python3
"""Run one explicitly supplied command and save a local JSON check receipt.

Python 3.8+, standard library only. This executes the command after -- with
your normal permissions. It never reads commands from a tracker, assigns a
grade, retries a command, or sends a receipt anywhere.

With --expect-failure it records a red control: the same acceptance check run
against a deliberately broken artifact. The recorder then exits 0 only when
the command completed with a failing exit code, and 1 when the check passed
anyway, which means the check could not see the break.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
import threading
import time


OUTPUT_LIMIT = 64 * 1024  # Retained bytes per stream; excess is still drained.


def now():
    return datetime.now(timezone.utc).isoformat()


def fingerprint(path):
    resolved = path.expanduser().resolve(strict=True)
    if not resolved.is_file():
        raise ValueError("artifact must be a regular file: {}".format(path))
    digest = hashlib.sha256()
    size = 0
    with resolved.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
            size += len(chunk)
    return {"resolved_path": str(resolved), "sha256": digest.hexdigest(), "bytes": size}


class StreamCapture:
    def __init__(self, pipe):
        self.pipe = pipe
        self.content = bytearray()
        self.digest = hashlib.sha256()
        self.bytes_seen = 0
        self.complete = False
        self.error = None
        self.lock = threading.Lock()
        self.thread = threading.Thread(target=self.read, daemon=True)

    def read(self):
        try:
            while True:
                chunk = os.read(self.pipe.fileno(), 16384)
                if not chunk:
                    with self.lock:
                        self.complete = True
                    break
                with self.lock:
                    self.digest.update(chunk)
                    self.bytes_seen += len(chunk)
                    self.content.extend(chunk[:max(0, OUTPUT_LIMIT - len(self.content))])
        except OSError as error:
            with self.lock:
                self.error = str(error)
        finally:
            self.pipe.close()

    def result(self):
        with self.lock:
            return {"text": self.content.decode("utf-8", errors="replace"),
                    "bytes_observed": self.bytes_seen, "bytes_retained": len(self.content),
                    "truncated": self.bytes_seen > len(self.content),
                    "observed_sha256": self.digest.hexdigest(),
                    "complete": self.complete, "error": self.error}


def stop_command(process):
    # Kill the launched POSIX process group, including ordinary children that
    # kept stdout/stderr open after the parent exited. This is not a sandbox.
    try:
        if os.name == "posix":
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()
    except ProcessLookupError:
        pass


def run_command(command, timeout):
    started = now()
    clock = time.monotonic()
    result = {"state": "not_started", "command_returncode": None,
              "started_at": started, "errors": []}
    try:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   shell=False, bufsize=0, start_new_session=os.name == "posix")
    except OSError as error:
        result["errors"].append("Command did not start: {}".format(error))
        result.update(finished_at=now(), duration_seconds=round(time.monotonic() - clock, 6))
        return result, 125
    captures = {"stdout": StreamCapture(process.stdout), "stderr": StreamCapture(process.stderr)}
    for capture in captures.values():
        capture.thread.start()
    result["state"] = "completed"
    try:
        while process.poll() is None or any(c.thread.is_alive() for c in captures.values()):
            if time.monotonic() - clock >= timeout:
                result["state"] = "timed_out"
                break
            time.sleep(0.01)
    except KeyboardInterrupt:
        result["state"] = "interrupted"
    finally:
        if result["state"] != "completed":
            try:
                stop_command(process)
            except OSError as error:
                result["errors"].append("Could not stop command: {}".format(error))
        try:
            result["command_returncode"] = process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            result["errors"].append("Command did not exit during cleanup")
        for name, capture in captures.items():
            capture.thread.join(timeout=1)
            result[name] = capture.result()
            if not result[name]["complete"] or result[name]["error"]:
                result["errors"].append("{} capture is incomplete".format(name))
    result.update(finished_at=now(), duration_seconds=round(time.monotonic() - clock, 6))
    if result["state"] == "timed_out":
        return result, 124
    if result["state"] == "interrupted":
        return result, 130
    if result["errors"]:
        result["state"] = "capture_error"
        return result, 125
    code = result["command_returncode"]
    return result, code if code >= 0 else 128 - code


def red_control_exit(receipt, exit_code):
    # Only a completed run that exited by itself says anything about the
    # check. A timeout, launch or capture error, interruption, or signal death
    # (for example an out-of-memory kill) keeps its own exit code and leaves
    # the expectation unknown rather than counting as the expected failure.
    if receipt["state"] != "completed" or receipt["command_returncode"] < 0:
        return exit_code
    receipt["expectation_met"] = receipt["command_returncode"] != 0
    return 0 if receipt["expectation_met"] else 1


def save(stream, receipt):
    stream.seek(0)
    json.dump(receipt, stream, ensure_ascii=False, indent=2)
    stream.write("\n")
    stream.truncate()
    stream.flush()
    os.fsync(stream.fileno())


def verify_destination(stream, path):
    if not os.path.samestat(os.fstat(stream.fileno()), path.lstat()):
        raise OSError("receipt path was replaced; refusing to overwrite the replacement")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="new receipt file; existing files are refused")
    parser.add_argument("--artifact", required=True, action="append", type=Path,
                        help="file to hash before and after; repeat for multiple files")
    parser.add_argument("--timeout", type=float, default=60, help="command/capture time limit, in seconds (default: 60; maximum: 3600)")
    parser.add_argument("--expect-failure", action="store_true",
                        help="red control: the command is expected to fail on a deliberately broken artifact; "
                             "exit 0 if it completed and failed, 1 if it passed")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="explicit command and arguments after --")
    args = parser.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("supply a command after --")
    if not math.isfinite(args.timeout) or not 0 < args.timeout <= 3600:
        parser.error("--timeout must be greater than 0 and at most 3600 seconds")
    receipt = {"schema_version": 1, "state": "prepared", "argv": command,
               "cwd": str(Path.cwd()), "prepared_at": now(), "timeout_seconds": args.timeout,
               "python_version": platform.python_version(), "platform": platform.system(),
               "output_limit_bytes_per_stream": OUTPUT_LIMIT,
               "text_encoding": "utf-8; invalid bytes replaced", "artifacts": [],
               "scope": "Local command observation; no grade, evidence authentication, or business-outcome verdict."}
    if args.expect_failure:
        receipt["expectation"] = "command fails (red control)"
        receipt["expectation_met"] = None
    try:
        for artifact in args.artifact:
            receipt["artifacts"].append({"path": str(artifact), "before": fingerprint(artifact)})
        args.output.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(str(args.output), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except (OSError, ValueError) as error:
        print("error: check was not run: {}".format(error), file=sys.stderr)
        return 2
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            # Leave a prepared receipt if this recorder is stopped abruptly;
            # a prepared or partial file is never a completed observation.
            save(stream, receipt)
            result, exit_code = run_command(command, args.timeout)
            receipt.update(result)
            verify_destination(stream, args.output)
            for artifact in receipt["artifacts"]:
                try:
                    artifact["after"] = fingerprint(Path(artifact["path"]))
                    artifact["changed"] = artifact["before"] != artifact["after"]
                except (OSError, ValueError) as error:
                    artifact.update(after=None, changed=None, error=str(error))
                    receipt["errors"].append("Could not fingerprint artifact after command: " + artifact["path"])
                    if receipt["state"] == "completed":
                        receipt["state"] = "capture_error"
                        exit_code = 125
            if args.expect_failure:
                exit_code = red_control_exit(receipt, exit_code)
            receipt["recorder_exit_code"] = exit_code
            save(stream, receipt)
            verify_destination(stream, args.output)
    except OSError as error:
        print("error: could not finish receipt: {}. The command may have run; inspect before retrying.".format(error), file=sys.stderr)
        return 125
    print("Saved {}: state={}, command exit={}, recorder exit={}".format(
        args.output, receipt["state"], receipt["command_returncode"], exit_code))
    if args.expect_failure and receipt["expectation_met"] is not None:
        print("Red control: " + ("the check failed as expected; confirm from the output that it failed for the broken part"
                                 if receipt["expectation_met"] else
                                 "the check PASSED on the broken artifact, so it cannot see this break"))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
