"""Install process and thread containment before receiving any document inputs."""

import ctypes
import errno
import os
import resource
import socket
from typing import Any

from evidoc.parsing.sandbox import ALLOWED

ALLOW = 0x7FFF0000
DENY = 0x00050000 | errno.EPERM


def _library() -> Any:
    lib = ctypes.CDLL("libseccomp.so.2")
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_attr_set.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint32]
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    lib.seccomp_release.restype = None
    return lib


def _apply(default: int, action: int, calls: tuple[str, ...]) -> None:
    lib = _library()
    policy = lib.seccomp_init(default)
    if not policy:
        raise RuntimeError("Isolation unavailable")
    try:
        # SCMP_FLTATR_CTL_TSYNC applies the policy to the native CPU thread pool.
        if lib.seccomp_attr_set(policy, 4, 1):
            raise RuntimeError("Thread synchronization unavailable")
        for name in calls:
            number = lib.seccomp_syscall_resolve_name(name.encode("ascii"))
            if number < 0 or lib.seccomp_rule_add(policy, action, number, 0):
                raise RuntimeError("Isolation rule unavailable")
        if lib.seccomp_load(policy):
            raise RuntimeError("Isolation unavailable")
    finally:
        lib.seccomp_release(policy)


def bootstrap(parent: int) -> None:
    libc = ctypes.CDLL(None, use_errno=True)
    # PR_SET_PDEATHSIG. Recheck PPID to cover the window before prctl.
    if libc.prctl(1, 9, 0, 0, 0) or os.getppid() != parent:
        raise RuntimeError("Worker parent is absent")
    resource.setrlimit(resource.RLIMIT_AS, (3 * 1024**3, 3 * 1024**3))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    _apply(ALLOW, DENY, ("socket", "socketpair", "io_uring_setup"))


def seal() -> None:
    for number in os.listdir("/proc/self/fd"):
        if int(number) < 3:
            continue
        try:
            os.fstat(int(number))
        except OSError as error:
            if error.errno != errno.EBADF:
                raise
        else:
            raise RuntimeError("Unexpected open descriptor in model process")
    resource.setrlimit(resource.RLIMIT_NOFILE, (3, 3))
    _apply(
        DENY,
        ALLOW,
        (*ALLOWED, "sched_yield", "getpid", "gettid", "sigaltstack"),
    )


def probe() -> None:
    """Exercise three denial paths and return no filesystem or credential information."""

    def open_file() -> None:
        os.close(os.open("/etc/passwd", os.O_RDONLY))

    def open_socket() -> None:
        socket.socket().close()

    def spawn() -> None:
        pid = os.fork()
        if pid == 0:
            os._exit(77)
        os.waitpid(pid, 0)

    for operation in (open_file, open_socket, spawn):
        try:
            operation()
        except OSError as error:
            if error.errno != errno.EPERM:
                raise
        else:
            raise RuntimeError("Isolation probe failed")
