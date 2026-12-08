import ctypes, os, subprocess, sys, time, uuid, tempfile, signal
lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
fn = lib.sandbox_check
fn.restype = ctypes.c_int
fn.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
NO_REPORT = 0x40000000
def ident(pid, marker, canary):
    a = fn(pid, b"mach-lookup", 2 | NO_REPORT, marker.encode())
    b = fn(pid, b"mach-lookup", 2 | NO_REPORT, canary.encode())
    return a == 0 and b != 0, a, b
d = os.path.realpath(tempfile.mkdtemp(prefix="v3p-explore-"))
marker = "com.jig.v3poc.identity." + uuid.uuid4().hex
canary = "com.jig.v3poc.canary." + uuid.uuid4().hex
prof = f'''(version 1)
(deny default)
(allow file-read* (literal "/") (subpath "/usr/lib") (subpath "/System/Library") (subpath "/usr/share") (literal "/dev/null"))
(allow file-read* process-exec* (literal "/usr/bin/perl") (literal "/bin/sleep"))
(allow process-fork)
(allow sysctl-read)
(allow signal (target self))
(allow mach-lookup (global-name "{marker}"))
'''
open(os.path.join(d, "p.sb"), "w").write(prof)
perl = r'''
use POSIX qw(setsid);
pipe(R, W);
my $p = fork();
if ($p == 0) {
  setsid();
  my $q = fork();
  if ($q == 0) {
    %ENV = ();
    print W "$$\n"; close W;
    exec {'/bin/sleep'} 'x', '60';
  }
  exit 0;
}
close W;
my $line = <R>;
print $line;
exit 0;
'''
t0 = time.time()
pr = subprocess.Popen(["/usr/bin/sandbox-exec", "-f", os.path.join(d, "p.sb"), "/usr/bin/perl", "-e", perl], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
line = pr.stdout.readline()
rc = pr.wait(timeout=20)
print("perl exit", rc, "elapsed", round(time.time()-t0, 3))
pid = int(line.strip())
ps = subprocess.run(["ps", "-o", "pid=,ppid=,pgid=,sess=,command=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
print("descendant ps:", ps)
print("identity:", ident(pid, marker, canary))
print("self identity:", ident(os.getpid(), marker, canary))
os.kill(pid, signal.SIGKILL)
time.sleep(0.2)
print("after kill alive?", subprocess.run(["ps", "-p", str(pid)], capture_output=True).returncode == 0, "identity:", ident(pid, marker, canary))
