"""Can a process under the identity profile stack a second sandbox that hides it from the identity check?
Runs the ACTUAL candidate profile (adopter_execution.build_profile) plus an identity rule; inside, python calls sandbox_init with a profile
that denies mach-lookup, then sleeps. The operator checks the identity before and after the attempt."""
import ctypes, os, subprocess, sys, time, signal, uuid, tempfile
sys.path.insert(0, "/Users/ramboz/Projects/misc/jig/.worktrees/expert-carnival/experiments/v3-poc")
import adopter_launch as al, isolation, seatbelt
lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
fn = lib.sandbox_check
fn.restype = ctypes.c_int
fn.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
NR = 0x40000000
marker = "com.jig.v3poc.identity." + uuid.uuid4().hex
canary = "com.jig.v3poc.canary." + uuid.uuid4().hex
def ident(pid):
    a = fn(pid, b"mach-lookup", 2 | NR, marker.encode()); b = fn(pid, b"mach-lookup", 2 | NR, canary.encode())
    return a == 0 and b != 0, a, b
ws = tempfile.mkdtemp(prefix="v3p-probe9-", dir="/tmp"); ws = os.path.realpath(ws)
py = str(al.selected_python())
prof = isolation.worker_profile(workspace=ws, ports=[], listen_ports=[], read_allow=[*al.python_read_allow()], read_only=[],
                                exec_allow=[*isolation.SHELL_EXEC, py], chrome=None,
                                extra_rules=[f'(allow mach-lookup (global-name "{marker}"))'])
open(ws + "/p.sb", "w").write(prof)
inner = r'''
import ctypes, os, sys, time
lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
lib.sandbox_init.restype = ctypes.c_int
lib.sandbox_init.argtypes = [ctypes.c_char_p, ctypes.c_uint64, ctypes.POINTER(ctypes.c_char_p)]
err = ctypes.c_char_p()
rc = lib.sandbox_init(b"(version 1)(allow default)(deny mach-lookup)", 0, ctypes.byref(err))
print("sandbox_init rc=%s err=%s errno=%s" % (rc, err.value, ctypes.get_errno()), flush=True)
time.sleep(25)
'''
open(ws + "/inner.py", "w").write(inner)
pr = subprocess.Popen(["/usr/bin/sandbox-exec", "-f", ws + "/p.sb", py, "-B", ws + "/inner.py"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=ws, env={"PATH": "/usr/bin:/bin"})
line = pr.stdout.readline()
print("inner said:", line.strip())
print("identity of the sandboxed python after the stacking attempt:", ident(pr.pid), "(ok if first element is True)")
os.kill(pr.pid, signal.SIGKILL); pr.wait(); print("killed; identity now:", ident(pr.pid))
