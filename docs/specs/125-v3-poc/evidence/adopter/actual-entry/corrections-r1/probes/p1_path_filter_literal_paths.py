import ctypes, ctypes.util, os, subprocess, sys, time, uuid
lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
print("python", sys.version.split()[0])
try:
    fn = lib.sandbox_check
    print("sandbox_check symbol present")
except AttributeError as e:
    print("no sandbox_check:", e); sys.exit(1)
fn.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int]  # fixed args; the path is variadic
fn.restype = ctypes.c_int
SANDBOX_FILTER_PATH = 1
NO_REPORT = 0x40000000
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
open("probe1.sb","w").write(prof)
p = subprocess.Popen(["/usr/bin/sandbox-exec","-f","probe1.sb","/bin/sleep","20"])
time.sleep(0.6)
print("child pid", p.pid)
def chk(pid, op, path):
    return fn(pid, op.encode(), SANDBOX_FILTER_PATH | NO_REPORT, path.encode())
for label, pid in (("sandboxed child", p.pid), ("self (unsandboxed)", os.getpid()), ("launchd", 1)):
    print(label, "marker:", chk(pid, "file-read-metadata", marker), "canary:", chk(pid, "file-read-metadata", canary), "errno", ctypes.get_errno())
p.kill(); p.wait()
