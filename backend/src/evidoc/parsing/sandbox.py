"""Install a fail-closed Linux syscall policy in the dedicated child."""

import ctypes
import errno
import resource

from evidoc.parsing.limits import CPU_SECONDS, MEMORY

# The child has only its input/output pipes and a write-only null stderr.
# In particular no open, socket, clone, exec, ioctl, ptrace or io_uring.
ALLOWED = (
    "read",
    "write",
    "close",
    "fstat",
    "lseek",
    "brk",
    "mmap",
    "mremap",
    "munmap",
    "mprotect",
    "madvise",
    "futex",
    "clock_gettime",
    "getrusage",
    "rt_sigaction",
    "rt_sigprocmask",
    "rt_sigreturn",
    "exit",
    "exit_group",
)


def isolate() -> None:
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    library = ctypes.CDLL("libseccomp.so.2")
    library.seccomp_init.argtypes = [ctypes.c_uint32]
    library.seccomp_init.restype = ctypes.c_void_p
    library.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    library.seccomp_syscall_resolve_name.restype = ctypes.c_int
    library.seccomp_rule_add.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_int,
        ctypes.c_uint,
    ]
    library.seccomp_rule_add.restype = ctypes.c_int
    library.seccomp_load.argtypes = [ctypes.c_void_p]
    library.seccomp_load.restype = ctypes.c_int
    library.seccomp_release.argtypes = [ctypes.c_void_p]
    library.seccomp_release.restype = None
    resource.setrlimit(resource.RLIMIT_NOFILE, (3, 3))
    policy = library.seccomp_init(0x00050000 | errno.EPERM)
    if not policy:
        raise RuntimeError("Parser isolation unavailable")
    try:
        for name in ALLOWED:
            number = library.seccomp_syscall_resolve_name(name.encode("ascii"))
            if number < 0 or library.seccomp_rule_add(policy, 0x7FFF0000, number, 0) != 0:
                raise RuntimeError("Parser isolation unavailable")
        if library.seccomp_load(policy) != 0:
            raise RuntimeError("Parser isolation unavailable")
    finally:
        library.seccomp_release(policy)
