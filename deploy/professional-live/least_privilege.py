"""Start child processes that do not need administrator rights without them.

Npcap is AdminOnly, so the launcher and the capture run elevated. The web server, the model worker and the browser
need none of that, but a child normally inherits the full token. ``Popen`` here is ``subprocess.Popen`` with one
difference: when this process runs above medium integrity, the child gets a restricted copy of its token with the
Administrators group disabled (deny only), administrator privileges removed and medium integrity. No Windows
setting changes. If such a token cannot be made, nothing is started (fail closed).
"""

import ctypes as c
from ctypes import wintypes as w
import os
import subprocess

MEDIUM = 0x2000
_LUA_TOKEN = 0x4
_ACCESS = 0x0001 | 0x0002 | 0x0008 | 0x0080       # assign primary, duplicate, query, adjust default
_USER, _OWNER, _DEFAULT_DACL, _INTEGRITY = 1, 4, 6, 25
_UNICODE_ENV, _EXTENDED = 0x400, 0x80000
_HANDLE_LIST = 0x00020002
_BREAKAWAY = 0x01000000       # CREATE_BREAKAWAY_FROM_JOB
K = c.WinDLL("kernel32", use_last_error=True)
A = c.WinDLL("advapi32", use_last_error=True)


class _SidAttr(c.Structure):
    _fields_ = [("sid", c.c_void_p), ("attributes", w.DWORD)]


class _StartupInfoEx(c.Structure):
    _fields_ = [("cb", w.DWORD), ("reserved", w.LPWSTR), ("desktop", w.LPWSTR), ("title", w.LPWSTR),
                *[(n, w.DWORD) for n in ("x", "y", "xs", "ys", "xc", "yc", "fill", "flags")],
                ("show", w.WORD), ("cb2", w.WORD), ("res2", c.c_void_p),
                ("stdin", w.HANDLE), ("stdout", w.HANDLE), ("stderr", w.HANDLE), ("attributes", c.c_void_p)]


class _ProcessInfo(c.Structure):
    _fields_ = [("process", w.HANDLE), ("thread", w.HANDLE), ("pid", w.DWORD), ("tid", w.DWORD)]


K.GetCurrentProcess.restype = w.HANDLE
K.CloseHandle.argtypes = [w.HANDLE]
K.LocalFree.argtypes = [c.c_void_p]
K.InitializeProcThreadAttributeList.argtypes = [c.c_void_p, w.DWORD, w.DWORD, c.POINTER(c.c_size_t)]
K.UpdateProcThreadAttribute.argtypes = [c.c_void_p, w.DWORD, c.c_size_t, c.c_void_p, c.c_size_t, c.c_void_p, c.c_void_p]
K.DeleteProcThreadAttributeList.argtypes = [c.c_void_p]
A.OpenProcessToken.argtypes = [w.HANDLE, w.DWORD, c.POINTER(w.HANDLE)]
A.GetTokenInformation.argtypes = [w.HANDLE, c.c_int, c.c_void_p, w.DWORD, c.POINTER(w.DWORD)]
A.SetTokenInformation.argtypes = [w.HANDLE, c.c_int, c.c_void_p, w.DWORD]
A.CreateRestrictedToken.argtypes = [w.HANDLE, w.DWORD, w.DWORD, c.c_void_p, w.DWORD, c.c_void_p, w.DWORD, c.c_void_p,
                                    c.POINTER(w.HANDLE)]
A.GetSidSubAuthorityCount.argtypes, A.GetSidSubAuthorityCount.restype = [c.c_void_p], c.POINTER(c.c_ubyte)
A.GetSidSubAuthority.argtypes, A.GetSidSubAuthority.restype = [c.c_void_p, w.DWORD], c.POINTER(w.DWORD)
A.GetLengthSid.argtypes = [c.c_void_p]
A.ConvertSidToStringSidW.argtypes = [c.c_void_p, c.POINTER(c.c_void_p)]
A.ConvertStringSidToSidW.argtypes = [w.LPCWSTR, c.POINTER(c.c_void_p)]
A.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [w.LPCWSTR, w.DWORD, c.POINTER(c.c_void_p), c.c_void_p]
A.GetSecurityDescriptorDacl.argtypes = [c.c_void_p, c.POINTER(w.BOOL), c.POINTER(c.c_void_p), c.POINTER(w.BOOL)]
A.CreateProcessAsUserW.argtypes = [w.HANDLE, w.LPCWSTR, w.LPWSTR, c.c_void_p, c.c_void_p, w.BOOL, w.DWORD, c.c_void_p,
                                   w.LPCWSTR, c.c_void_p, c.POINTER(_ProcessInfo)]


def _ok(value):
    if not value:
        raise c.WinError(c.get_last_error())
    return value


def _query(token, kind):
    size = w.DWORD()
    A.GetTokenInformation(token, kind, None, 0, c.byref(size))
    buffer = c.create_string_buffer(size.value or 1)
    _ok(A.GetTokenInformation(token, kind, buffer, size, c.byref(size)))
    return buffer


def _own_token():
    token = w.HANDLE()
    _ok(A.OpenProcessToken(K.GetCurrentProcess(), _ACCESS, c.byref(token)))
    return token


def integrity(token=None):
    """Mandatory integrity level (0x2000 medium, 0x3000 high) of a token, by default this process."""
    own = _own_token() if token is None else None
    try:
        label = _query(own or token, _INTEGRITY)
        sid = _SidAttr.from_buffer(label).sid
        return A.GetSidSubAuthority(sid, A.GetSidSubAuthorityCount(sid)[0] - 1)[0]
    finally:
        if own:
            K.CloseHandle(own)


def restricted_token():
    """A primary token of the same user without administrator rights, at medium integrity."""
    own, token, keep = _own_token(), w.HANDLE(), []
    try:
        _ok(A.CreateRestrictedToken(own, _LUA_TOKEN, 0, None, 0, None, 0, None, c.byref(token)))
        user = _query(token, _USER)
        user_sid = _SidAttr.from_buffer(user).sid
        text = c.c_void_p()
        _ok(A.ConvertSidToStringSidW(user_sid, c.byref(text)))
        keep.append(text)
        # New objects belong to the person, not to the (now disabled) Administrators group.
        _ok(A.SetTokenInformation(token, _OWNER, c.byref(c.c_void_p(user_sid)), c.sizeof(c.c_void_p)))
        descriptor, present, defaulted, dacl = c.c_void_p(), w.BOOL(), w.BOOL(), c.c_void_p()
        _ok(A.ConvertStringSecurityDescriptorToSecurityDescriptorW(
            f"D:(A;;GA;;;{c.wstring_at(text)})(A;;GA;;;SY)", 1, c.byref(descriptor), None))
        keep.append(descriptor)
        _ok(A.GetSecurityDescriptorDacl(descriptor, c.byref(present), c.byref(dacl), c.byref(defaulted)))
        _ok(A.SetTokenInformation(token, _DEFAULT_DACL, c.byref(dacl), c.sizeof(c.c_void_p)))
        medium = c.c_void_p()
        _ok(A.ConvertStringSidToSidW(f"S-1-16-{MEDIUM}", c.byref(medium)))
        keep.append(medium)
        label = _SidAttr(medium, 0x20)
        _ok(A.SetTokenInformation(token, _INTEGRITY, c.byref(label), c.sizeof(label) + A.GetLengthSid(medium)))
        if integrity(token) != MEDIUM:
            raise OSError("restricted token is not at medium integrity")
        return token
    except OSError:
        if token:
            K.CloseHandle(token)
        raise
    finally:
        for pointer in keep:
            K.LocalFree(pointer)
        K.CloseHandle(own)


class Popen(subprocess.Popen):
    """subprocess.Popen whose child never runs above medium integrity. Lists of arguments only, no shell."""

    def _execute_child(self, args, executable, preexec_fn, close_fds, pass_fds, cwd, env, startupinfo, creationflags,
                       shell, p2cread, p2cwrite, c2pread, c2pwrite, errread, errwrite, *rest):
        if integrity() <= MEDIUM:
            return super()._execute_child(args, executable, preexec_fn, close_fds, pass_fds, cwd, env, startupinfo,
                                          creationflags, shell, p2cread, p2cwrite, c2pread, c2pwrite, errread,
                                          errwrite, *rest)
        token = attributes = None
        try:
            if shell or startupinfo is not None or -1 in (p2cread, c2pwrite, errwrite):
                raise ValueError("unsupported option for a restricted child")
            handles = list(dict.fromkeys(int(h) for h in (p2cread, c2pwrite, errwrite)))
            size = c.c_size_t()
            K.InitializeProcThreadAttributeList(None, 1, 0, c.byref(size))
            attributes = c.create_string_buffer(size.value)
            _ok(K.InitializeProcThreadAttributeList(attributes, 1, 0, c.byref(size)))
            listed = (w.HANDLE * len(handles))(*handles)         # only these three handles are inherited
            _ok(K.UpdateProcThreadAttribute(attributes, 0, _HANDLE_LIST, listed, c.sizeof(listed), None, None))
            info = _StartupInfoEx(cb=c.sizeof(_StartupInfoEx), flags=0x100, stdin=int(p2cread), stdout=int(c2pwrite),
                                  stderr=int(errwrite), attributes=c.addressof(attributes))
            block = None if env is None else c.create_unicode_buffer(
                "".join(f"{k}={v}\0" for k, v in sorted(env.items(), key=lambda kv: kv[0].upper())) + "\0")
            command = c.create_unicode_buffer(subprocess.list2cmdline([os.fspath(a) for a in args]))
            process = _ProcessInfo()
            token = restricted_token()
            _ok(A.CreateProcessAsUserW(token, executable, command, None, None, True,
                                       creationflags | _UNICODE_ENV | _EXTENDED, block,
                                       None if cwd is None else os.fspath(cwd), c.byref(info), c.byref(process)))
            self._child_created = True
            self._handle = subprocess.Handle(process.process)
            self.pid = process.pid
            K.CloseHandle(process.thread)
        finally:
            if attributes is not None:
                K.DeleteProcThreadAttributeList(attributes)
            if token is not None:
                K.CloseHandle(token)
            self._close_pipe_fds(p2cread, p2cwrite, c2pread, c2pwrite, errread, errwrite)


def open_url(url, *, popen=None, outside=False):
    """Open the default browser without administrator rights. The address is ours, never user input.

    The browser leaves the job of the application, so that it neither uses up the memory limit nor
    ends with the application. With ``outside`` it is not opened at all if Windows refuses that;
    the caller then shows the address. Without it there is no such job to leave."""
    system = os.path.join(os.environ["SYSTEMROOT"], "System32", "rundll32.exe")
    null = subprocess.DEVNULL
    start, asked = popen or Popen, [system, "url.dll,FileProtocolHandler", url]
    try:
        return start(asked, stdin=null, stdout=null, stderr=null, creationflags=_BREAKAWAY)
    except PermissionError:
        if outside:
            raise
        return start(asked, stdin=null, stdout=null, stderr=null)
