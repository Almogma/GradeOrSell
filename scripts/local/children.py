"""The programs that make up the application. They end when this one does, however it ends."""

import ctypes
import os
import signal
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

from place import APART, ProblemError, say


class Children:
    def __init__(self, env: dict[str, str]) -> None:
        self._env = env
        self._running: dict[str, subprocess.Popen[str]] = {}
        self._tie = _Tie()

    def start(self, name: str, folder: Path, *command: object) -> None:
        process = subprocess.Popen(
            [str(part) for part in command],
            cwd=folder,
            env=self._env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
            creationflags=APART,
            start_new_session=True,
        )
        self._tie.add(process)
        self._running[name] = process
        threading.Thread(target=_show, args=(name, process), daemon=True).start()

    def must_run(self) -> None:
        for name, process in self._running.items():
            if process.poll() is not None:
                raise ProblemError(f"{name} stopped. Its last lines above say why.")

    def stop(self) -> None:
        self._tie.end()
        for process in self._running.values():
            process.wait(timeout=30)


def _show(name: str, process: subprocess.Popen[str]) -> None:
    for line in process.stdout or ():
        say(f"[{name}] {line.rstrip()}")


if sys.platform == "win32":
    from ctypes import wintypes

    class _Tie:
        """A Windows job object. Windows ends every process in it together with this one."""

        def __init__(self) -> None:
            kernel = self._kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            handle, number = wintypes.HANDLE, wintypes.DWORD
            kernel.CreateJobObjectW.restype = handle
            kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
            kernel.SetInformationJobObject.argtypes = [
                handle, ctypes.c_int, ctypes.c_void_p, number,
            ]  # fmt: skip
            kernel.AssignProcessToJobObject.argtypes = [handle, handle]
            kernel.TerminateJobObject.argtypes = [handle, wintypes.UINT]
            self._job = kernel.CreateJobObjectW(None, None)
            # JOBOBJECT_EXTENDED_LIMIT_INFORMATION has 144 bytes on 64 bits, the flags at 16.
            limits = ctypes.create_string_buffer(144)
            ctypes.c_uint32.from_buffer(limits, 16).value = 0x2000  # KILL_ON_JOB_CLOSE
            if not kernel.SetInformationJobObject(self._job, 9, limits, 144):
                raise ctypes.WinError(ctypes.get_last_error())

        def add(self, process: subprocess.Popen[str]) -> None:
            own: Any = process
            if not self._kernel.AssignProcessToJobObject(self._job, int(own._handle)):
                raise ctypes.WinError(ctypes.get_last_error())

        def end(self) -> None:
            self._kernel.TerminateJobObject(self._job, 0)

else:

    class _Tie:
        """Each program leads a group of its own, so its helpers end with it."""

        def __init__(self) -> None:
            self._groups: list[int] = []

        def add(self, process: subprocess.Popen[str]) -> None:
            self._groups.append(process.pid)

        def end(self) -> None:
            for group in self._groups:
                try:
                    os.killpg(group, signal.SIGKILL)
                except ProcessLookupError:
                    continue
