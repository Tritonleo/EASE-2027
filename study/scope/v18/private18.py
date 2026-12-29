"""Start the historical test executable on its own non-interactive Windows desktop.
No desktop switch, input or inspection. Limit inherited handles to redirection files.
"""
import ctypes as ct
from ctypes import wintypes as wt
import msvcrt
import os
import subprocess
import tempfile
import uuid


class Startup(ct.Structure):
    _fields_ = [("cb",wt.DWORD), ("reserved",wt.LPWSTR), ("desktop",wt.LPWSTR), ("title",wt.LPWSTR),
                *[(x,wt.DWORD) for x in ("x","y","cx","cy","cols","rows","fill","flags")],
                ("show",wt.WORD), ("bytes",wt.WORD), ("extra",ct.c_void_p),
                ("stdin",wt.HANDLE), ("stdout",wt.HANDLE), ("stderr",wt.HANDLE)]


class Info(ct.Structure):
    _fields_ = [("process",wt.HANDLE), ("thread",wt.HANDLE), ("pid",wt.DWORD), ("tid",wt.DWORD)]


def bind(dll, name, types, result=wt.BOOL):
    fn = getattr(dll,name)
    fn.argtypes, fn.restype = types, result
    return fn


user = ct.WinDLL("user32",use_last_error=True)
kernel = ct.WinDLL("kernel32",use_last_error=True)
create = bind(user,"CreateDesktopW",[wt.LPCWSTR,ct.c_void_p,ct.c_void_p,wt.DWORD,wt.DWORD,ct.c_void_p],wt.HANDLE)
close_desktop = bind(user,"CloseDesktop",[wt.HANDLE])
start = bind(kernel,"CreateProcessW",[wt.LPCWSTR,wt.LPWSTR,ct.c_void_p,ct.c_void_p,wt.BOOL,wt.DWORD,
                                    ct.c_void_p,wt.LPCWSTR,ct.POINTER(Startup),ct.POINTER(Info)])
wait = bind(kernel,"WaitForSingleObject",[wt.HANDLE,wt.DWORD],wt.DWORD)
terminate = bind(kernel,"TerminateProcess",[wt.HANDLE,wt.UINT])
exitcode = bind(kernel,"GetExitCodeProcess",[wt.HANDLE,ct.POINTER(wt.DWORD)])
close = bind(kernel,"CloseHandle",[wt.HANDLE])


def execute(exe, args, cwd, env, sandbox, timeout=50):
    name = "study_" + uuid.uuid4().hex
    desk = create(name, None, None, 0, 0x01ff, None)
    if not desk:
        raise ct.WinError(ct.get_last_error())
    argv = [str(exe), *map(str, args)]
    cli = ct.create_unicode_buffer(subprocess.list2cmdline(argv))
    block = ct.create_unicode_buffer("\0".join(k+"="+str(env[k]) for k in sorted(env,key=str.upper)) + "\0")
    startup, info = Startup(), Info()
    startup.cb, startup.desktop = ct.sizeof(startup), name
    startup.flags, startup.show = 0x101, 0  # STARTF_USESHOWWINDOW | STARTF_USESTDHANDLES, SW_HIDE
    try:
        with open(os.devnull,"rb") as inp, tempfile.TemporaryFile(dir=sandbox) as out, tempfile.TemporaryFile(dir=sandbox) as err:
            handles = [msvcrt.get_osfhandle(f.fileno()) for f in (inp,out,err)]
            startup.stdin, startup.stdout, startup.stderr = handles
            for h in handles:
                os.set_handle_inheritable(h, True)
            try:
                if not start(str(exe),cli,None,None,True,0x08000400,block,str(cwd),ct.byref(startup),ct.byref(info)):
                    raise ct.WinError(ct.get_last_error())
            finally:
                for h in handles:
                    os.set_handle_inheritable(h, False)
            if wait(info.process,timeout*1000) != 0:
                terminate(info.process, 124)
                wait(info.process, 5000)
                raise subprocess.TimeoutExpired(argv, timeout)
            code = wt.DWORD()
            if not exitcode(info.process,ct.byref(code)):
                raise ct.WinError(ct.get_last_error())
            out.seek(0)
            err.seek(0)
            return subprocess.CompletedProcess(argv,code.value,out.read(),err.read())
    finally:
        if info.thread:
            close(info.thread)
        if info.process:
            close(info.process)
        close_desktop(desk)
