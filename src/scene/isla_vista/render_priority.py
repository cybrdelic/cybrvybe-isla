"""Exclusive device transfer for private Studio workers on Windows."""
from contextlib import contextmanager
import ctypes
from ctypes import wintypes as w
import time
from studio_queue import event_name, signalled


class ProcessEntry(ctypes.Structure):
    _fields_ = [('dwSize', w.DWORD), ('cntUsage', w.DWORD), ('pid', w.DWORD),
                ('heap', ctypes.c_size_t), ('module', w.DWORD), ('threads', w.DWORD),
                ('parent', w.DWORD), ('priority', w.LONG), ('flags', w.DWORD),
                ('exe', w.WCHAR * 260)]


def studios():
    """Fail closed if Windows cannot enumerate the processes in this session."""
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateToolhelp32Snapshot.restype = w.HANDLE
    raw = kernel.CreateToolhelp32Snapshot(2, 0)
    if raw in (None, w.HANDLE(-1).value):
        raise ctypes.WinError(ctypes.get_last_error())
    snap = w.HANDLE(raw)
    try:
        p = ProcessEntry()
        p.dwSize = ctypes.sizeof(p)
        if not kernel.Process32FirstW(snap, ctypes.byref(p)):
            raise ctypes.WinError(ctypes.get_last_error())
        ids = set()
        while True:
            if p.exe.lower() in ('cybrvybe_studio.exe', 'cybrvybe_engine.exe'):
                ids.add(p.pid)
            if not kernel.Process32NextW(snap, ctypes.byref(p)):
                if ctypes.get_last_error() != 18:  # ERROR_NO_MORE_FILES
                    raise ctypes.WinError(ctypes.get_last_error())
                return ids
    finally:
        kernel.CloseHandle(snap)


class Preempted(RuntimeError):
    pass


class PrivateDevice:
    def __init__(self, build, solo):
        self.build, self.solo = build, solo
        self.control = set()
        self.checks = 0
        self.observed = set()

    def check(self, pid=None, *, inventory=False):
        if signalled(self.build, 'foreground'):
            raise Preempted('Player resumed. Discarding private render.')
        if not self.solo and not all(signalled(self.build, k) for k in ('allow','parked','released')):
            raise Preempted('Desktop withdrew the private render lease')
        if inventory:
            active = studios() - self.control
            if active - {pid}:
                raise Preempted(f'Other Studio process present: {sorted(active - {pid})}')
            if pid in active:
                self.checks += 1
                self.observed.add(pid)


@contextmanager
def private_device(build, *, solo=False, timeout=90):
    """Caller owns frontage-gpu.lock. Request release before creating a device.

    A solo trace is explicitly requested with the desktop completely closed.
    It never sets or retains the desktop's allow or parked events.
    """
    state = PrivateDevice(build, solo)
    if solo:
        state.check(inventory=True)
    else:
        if not signalled(build,'parked') or not signalled(build,'allow'):
            raise Preempted('Studio resumed before transfer')
        state.control = studios()
        if len(state.control) != 1:
            raise Preempted('Expected one parked desktop before device transfer')
    kernel = ctypes.windll.kernel32
    kernel.CreateEventW.restype = w.HANDLE
    request = w.HANDLE(kernel.CreateEventW(None, True, False, event_name(build, 'private')))
    if not request:
        raise ctypes.WinError()
    try:
        if not kernel.SetEvent(request):
            raise ctypes.WinError()
        deadline = time.monotonic() + timeout
        while not solo and not signalled(build, 'released'):
            if not signalled(build, 'parked') or not signalled(build, 'allow'):
                raise Preempted('Desktop resumed during transfer')
            if time.monotonic() >= deadline:
                raise TimeoutError('Desktop did not confirm renderer shutdown')
            time.sleep(.05)
        state.check(inventory=True)
        yield state
    finally:
        kernel.ResetEvent(request)
        kernel.CloseHandle(request)


def run_render(device, cmd, *, commands, log, timeout, **options):
    """Own just this daemon, including legacy copied binaries with no wake check."""
    import subprocess
    device.check(inventory=True)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT,
                            text=True, **options)
    try:
        end = time.monotonic() + timeout
        pending = commands
        while True:
            try:
                proc.communicate(input=pending, timeout=.05)
                break
            except subprocess.TimeoutExpired:
                pending = None  # communicate retries must not send the batch twice
                device.check()
                if time.monotonic() >= end:
                    raise
        if proc.returncode == 75:
            raise Preempted('Agent yielded to desktop')
        device.check()
        return proc.returncode
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=30)
        if not proc.stdin.closed:
            proc.stdin.close()
