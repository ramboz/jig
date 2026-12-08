import ctypes, os, subprocess, sys, time, uuid, tempfile
lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
fn = lib.sandbox_check
fn.restype = ctypes.c_int
fn.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
NO_REPORT = 0x40000000
GLOBAL_NAME = 2
def chk(pid, op, typ, name):
    ctypes.set_errno(0)
    return fn(pid, op, typ | NO_REPORT, name.encode()), ctypes.get_errno()
d = os.path.realpath(tempfile.mkdtemp(prefix="v3p-explore-"))
marker = "com.jig.v3poc.identity." + uuid.uuid4().hex
canary = "com.jig.v3poc.canary." + uuid.uuid4().hex
prof = f'''(version 1)
(deny default)
(allow file-read* (literal "/") (subpath "/usr/lib") (subpath "/System/Library") (subpath "/usr/share") (literal "/dev/null"))
(allow process-fork)
(allow process-exec* (literal "/bin/sleep"))
(allow file-read* (literal "/bin/sleep"))
(allow mach-lookup (global-name "{marker}"))
'''
open(os.path.join(d, "p.sb"), "w").write(prof)
p = subprocess.Popen(["/usr/bin/sandbox-exec", "-f", os.path.join(d, "p.sb"), "/bin/sleep", "20"])
time.sleep(0.6)
op = b"mach-lookup"
for label, pid in (("sandboxed child", p.pid), ("self", os.getpid()), ("launchd", 1), ("dead pid 999999", 999999)):
    print(f"{label:18} marker={chk(pid, op, GLOBAL_NAME, marker)} canary={chk(pid, op, GLOBAL_NAME, canary)}")
p.kill(); p.wait()
print("after exit child pid", p.pid, "marker", chk(p.pid, op, GLOBAL_NAME, marker))
