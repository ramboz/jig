import ctypes, os, subprocess, sys, time, uuid, tempfile
lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
fn = lib.sandbox_check
fn.restype = ctypes.c_int
fn.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
NO_REPORT = 0x40000000
def chk(pid, op, path):
    ctypes.set_errno(0)
    return fn(pid, op, 1 | NO_REPORT, os.fsencode(path)), ctypes.get_errno()
d = os.path.realpath(tempfile.mkdtemp(prefix="v3p-explore-"))
marker = os.path.join(d, "marker-" + uuid.uuid4().hex); open(marker, "w").close()
canary = os.path.join(d, "canary-" + uuid.uuid4().hex); open(canary, "w").close()
prof = f'''(version 1)
(deny default)
(allow file-read* (literal "/") (subpath "/usr/lib") (subpath "/System/Library") (subpath "/usr/share") (literal "/dev/null"))
(allow process-fork)
(allow process-exec* (literal "/bin/sleep"))
(allow file-read* (literal "/bin/sleep"))
(allow file-read-metadata (literal "{marker}"))
'''
open(os.path.join(d, "p.sb"), "w").write(prof)
p = subprocess.Popen(["/usr/bin/sandbox-exec", "-f", os.path.join(d, "p.sb"), "/bin/sleep", "20"])
time.sleep(0.6)
op = b"file-read-metadata"
for label, pid in (("sandboxed child", p.pid), ("self", os.getpid()), ("launchd", 1), ("dead pid 999999", 999999)):
    print(f"{label:18} marker={chk(pid, op, marker)} canary={chk(pid, op, canary)}")
p.kill(); p.wait()
print("after exit child pid", p.pid, "marker", chk(p.pid, op, marker), "canary", chk(p.pid, op, canary))
