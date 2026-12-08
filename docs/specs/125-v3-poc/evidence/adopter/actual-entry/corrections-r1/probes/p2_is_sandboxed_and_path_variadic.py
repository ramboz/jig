import ctypes, os, subprocess, sys, time, uuid
lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
fn = lib.sandbox_check
fn.restype = ctypes.c_int
NO_REPORT = 0x40000000
def sandboxed(pid):
    fn.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
    return fn(pid, None, 0)
marker = "/private/tmp/v3p-explore-marker-" + uuid.uuid4().hex
canary = "/private/tmp/v3p-explore-canary-" + uuid.uuid4().hex
prof = f'''(version 1)
(deny default)
(allow file-read* (literal "/") (subpath "/usr/lib") (subpath "/System/Library") (subpath "/usr/share") (literal "/dev/null"))
(allow process-fork)
(allow process-exec* (literal "/bin/sleep"))
(allow file-read* (literal "/bin/sleep"))
(allow file-read-metadata (literal "{marker}"))
'''
open("probe2.sb","w").write(prof)
p = subprocess.Popen(["/usr/bin/sandbox-exec","-f","probe2.sb","/bin/sleep","20"])
time.sleep(0.6)
for label, pid in (("sandboxed child", p.pid), ("self", os.getpid()), ("launchd", 1), ("bogus pid", 999999)):
    print(label, "is-sandboxed(op=NULL):", sandboxed(pid), "errno", ctypes.get_errno())
# variadic path form
def chk(pid, op, path, typ=1):
    fn.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p]
    return fn(pid, op, typ | NO_REPORT, path)
for label, pid in (("sandboxed child", p.pid), ("self", os.getpid())):
    print(label, "root-allowed?", chk(pid, b"file-read-metadata", b"/"), "marker", chk(pid, b"file-read-metadata", marker.encode()), "canary", chk(pid, b"file-read-metadata", canary.encode()))
p.kill(); p.wait()
