import os, subprocess, sys, time, tempfile
sys.path.insert(0, "/Users/ramboz/Projects/misc/jig/.worktrees/expert-carnival/experiments/v3-poc")
import adopter_execution as ae, adopter_launch as al, isolation
ident = ae.SandboxIdentity()
base = os.path.realpath(tempfile.mkdtemp(prefix="v3p-dbg-", dir="/tmp"))
py = str(al.selected_python())
print("selected python:", py, "realpath:", os.path.realpath(py))
prof = isolation.worker_profile(workspace=base, ports=[], listen_ports=[], read_allow=[*al.python_read_allow()], read_only=[],
                                exec_allow=[*isolation.SHELL_EXEC, py], chrome=None, extra_rules=[ident.rule()])
open(base + "/p.sb", "w").write(prof)
code = r'''
import os, sys
print("sys.executable", sys.executable, flush=True)
r, w = os.pipe()
if os.fork() == 0:
    os.setsid()
    if os.fork() == 0:
        errf = os.open(%r, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
        os.dup2(errf, 2)
        os.write(w, str(os.getpid()).encode() + b"\n")
        try:
            os.execve(sys.executable, [sys.executable, "-B", "-c", "import time; time.sleep(8)"], {})
        except Exception as e:
            os.write(2, repr(e).encode())
            os._exit(3)
    os._exit(0)
os.close(w)
print("pid", os.read(r, 32).decode().strip(), flush=True)
''' % (base + "/err.txt")
open(base + "/f.py", "w").write(code)
p = subprocess.Popen([isolation.SANDBOX_EXEC, "-f", base + "/p.sb", py, "-B", base + "/f.py"], cwd=base, env={"PATH": "/usr/bin:/bin"},
                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
out, err = p.communicate(timeout=20)
print("OUT:", out)
print("ERR:", err[:500])
time.sleep(1.0)
print("err.txt:", open(base + "/err.txt").read()[:500])
