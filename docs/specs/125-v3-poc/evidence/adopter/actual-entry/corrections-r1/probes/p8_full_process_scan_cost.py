import ctypes, os, subprocess, time, collections
lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
fn = lib.sandbox_check
fn.restype = ctypes.c_int
fn.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
NO_REPORT = 0x40000000
out = subprocess.run(["/bin/ps", "-axo", "pid=,uid=,stat="], capture_output=True, text=True).stdout.split("\n")
rows = [l.split() for l in out if l.strip()]
t0 = time.perf_counter()
dist = collections.Counter()
me = os.getuid()
for pid, uid, stat in rows:
    a = fn(int(pid), b"mach-lookup", 2 | NO_REPORT, b"com.jig.v3poc.identity.x")
    b = fn(int(pid), b"mach-lookup", 2 | NO_REPORT, b"com.jig.v3poc.deny.x")
    dist[(int(uid) == me, a, b)] += 1
dt = time.perf_counter() - t0
print("processes", len(rows), "elapsed_ms", round(dt * 1000, 1))
for k, v in sorted(dist.items(), key=lambda kv: -kv[1]):
    print("same_uid=%s allowed_rc=%s denied_rc=%s -> %d" % (k + (v,)))
