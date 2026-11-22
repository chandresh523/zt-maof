#!/usr/bin/env python3
"""v5_runner.py (v5.1) -- runs v5_check.py on Kaggle's two T4 GPUs, every step bounded and visible.

    python -u v5_runner.py --root /kaggle/working --gpu0 "20 22 24" --gpu1 "21 23 25"

v5.0 hung on Kaggle for hours before writing any output, and its logs were invisible. v5.1 changes only how
the runs are driven; the attacks are unchanged:
  * one watchdog enforces --hard-min over everything (setup, test run, seeds). At the limit it kills every
    child process group, packs what exists and exits;
  * every step has its own time limit (package install, test run);
  * every line every child writes is printed here as it appears, prefixed [setup], [test] or [s20] etc.;
  * a status line every 2 minutes;
  * model weights go to /tmp, so <root> holds only results (a few MB);
  * <root>/results_v5_kaggle.zip is rewritten every 2 minutes and after every seed, including partial
    results (v5_seed<k>.partial.json after parts A and B).
Steps: 1 install the v4 package versions (cloud_v4.install), 2 check the v4 code against
PREREGISTRATION_v4.sha256, 3 record the SHA-256 of the v5 files, 4 a tiny test run, 5 one worker per GPU."""
import argparse
import glob
import itertools
import hashlib
import os
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cloud_v4 as CL  # noqa: E402

T0 = time.time()
V5_FILES = ("v5_check.py", "v5_runner.py", "v5_committees.json")
STOP = threading.Event()
LOCK = threading.Lock()
TAIL_LOCK = threading.Lock()
CHILDREN = {}            # name -> Popen (each in its own process group)
TAILS = {}               # log path -> [prefix, offset, partial line]
RUNNING = {}             # seed -> (gpu, start time)
DONE, FAILED = [], []
ROOT = None


def say(*a):
    m = int((time.time() - T0) // 60)
    print(time.strftime("[%H:%M:%S") + f" +{m:3d}m]", *a, flush=True)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def pack():
    with LOCK:
        z = os.path.join(ROOT, "results_v5_kaggle.zip")
        pats = ["v5/v5_seed*.json", "v5/v5_votes_seed*.npz", "logs_v5/*.log", "pip_freeze.txt", "v5_hashes.txt"]
        with zipfile.ZipFile(z + ".tmp", "w", zipfile.ZIP_DEFLATED) as zf:
            for pat in pats:
                for f in sorted(glob.glob(os.path.join(ROOT, pat))):
                    zf.write(f, arcname=os.path.relpath(f, ROOT))
        os.replace(z + ".tmp", z)
        return os.path.getsize(z)


def tail_text(path, n=30):
    try:
        return "\n".join(open(path, errors="replace").read().splitlines()[-n:])
    except OSError:
        return ""


# ------------------------------------------------------------------ children, logs, watchdog
def start(name, cmd, log_path, prefix, env):
    lf = open(log_path, "a")
    lf.write(f"$ {' '.join(shlex.quote(c) for c in cmd)}\n")
    lf.flush()
    p = subprocess.Popen(cmd, cwd=HERE, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         env=env, start_new_session=True)
    lf.close()
    with LOCK:
        CHILDREN[name] = p
        TAILS.setdefault(log_path, [prefix, 0, ""])
    return p


def kill(p):
    if p.poll() is not None:
        return
    for sig, wait in ((signal.SIGTERM, 5), (signal.SIGKILL, 2)):
        try:
            os.killpg(p.pid, sig)
        except (ProcessLookupError, PermissionError):
            return
        try:
            p.wait(timeout=wait)
            return
        except subprocess.TimeoutExpired:
            pass


def kill_all():
    with LOCK:
        ps = list(CHILDREN.values())
    for p in ps:
        kill(p)


def flush_tails():
    with TAIL_LOCK:
        _flush_tails()


def _flush_tails():
    with LOCK:
        items = list(TAILS.items())
    for path, st in items:
        try:
            with open(path, "rb") as fh:
                fh.seek(st[1])
                data = fh.read()
        except OSError:
            continue
        if not data:
            continue
        st[1] += len(data)
        text = st[2] + data.decode("utf-8", errors="replace").replace("\r", "\n")
        lines = text.split("\n")
        st[2] = lines.pop()
        for ln in lines:
            if ln.strip():
                print(f"{st[0]} {ln}", flush=True)


def tailer():
    while True:
        flush_tails()
        time.sleep(1.5)


def watchdog(hard_s):
    while time.time() - T0 < hard_s:
        time.sleep(5)
    say(f"HARD STOP at {hard_s / 60:g} min: stopping every run, keeping what is finished")
    STOP.set()
    kill_all()
    flush_tails()
    size = pack()
    say(f"finished seeds: {sorted(DONE)}; stopped or failed: {sorted(FAILED + list(RUNNING))}. "
        f"results_v5_kaggle.zip ({size / 1e6:.1f} MB) is in {ROOT}: download it and give it to Claude.")
    os._exit(0)


def run_step(name, cmd, log_path, prefix, env, timeout_s):
    """Run one bounded step; returns the exit code, or None if it timed out or the runner is stopping."""
    p = start(name, cmd, log_path, prefix, env)
    t = time.time()
    while p.poll() is None:
        if STOP.is_set():
            kill(p)
            return None
        if time.time() - t > timeout_s:
            say(f"{name}: no result after {timeout_s / 60:g} min, stopping it")
            kill(p)
            flush_tails()
            return None
        time.sleep(2)
    flush_tails()
    return p.returncode


def result_path(root_v5, s):
    hits = [f for f in glob.glob(os.path.join(root_v5, f"v5_seed{s}.json"))
            + glob.glob(os.path.join(root_v5, f"v5_seed{s}_smoke*.json"))]
    return hits[0] if hits else None


def worker(py, dev, gpu, seeds, budget_s, seed_args):
    for s in seeds:
        out = os.path.join(ROOT, "v5")
        if result_path(out, s):
            say(f"GPU{gpu}: seed {s} already finished")
            continue
        if STOP.is_set():
            return
        if time.time() - T0 > budget_s:
            say(f"GPU{gpu}: past {budget_s / 60:.0f} min, not starting seed {s}")
            return
        ck = f"/tmp/zt_v5_ckpt/seed{s}"
        cmd = [py, "-u", "v5_check.py", "--seed", str(s), "--out", out, "--device", dev, "--ckpt-dir", ck] + seed_args
        say(f"GPU{gpu}: seed {s} started")
        with LOCK:
            RUNNING[s] = (gpu, time.time())
        t = time.time()
        rc = run_step(f"seed{s}", cmd, os.path.join(ROOT, "logs_v5", f"v5_seed{s}.log"), f"[s{s}]",
                      CL.env_for(gpu), timeout_s=10 ** 9)
        with LOCK:
            RUNNING.pop(s, None)
        if rc == 0 and result_path(out, s):
            DONE.append(s)
            say(f"GPU{gpu}: seed {s} finished in {(time.time() - t) / 60:.1f} min")
        elif rc is not None:
            FAILED.append(s)
            say(f"GPU{gpu}: seed {s} FAILED (exit {rc}); its log is in logs_v5/v5_seed{s}.log")
        shutil.rmtree(ck, ignore_errors=True)
        pack()


def main():
    global ROOT
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--gpu0", default="20 22 24")
    ap.add_argument("--gpu1", default="21 23 25")
    ap.add_argument("--budget-min", type=float, default=90.0, help="start no seed after this many minutes")
    ap.add_argument("--hard-min", type=float, default=150.0, help="stop everything after this many minutes")
    ap.add_argument("--install-timeout-min", type=float, default=25.0)
    ap.add_argument("--test-timeout-min", type=float, default=15.0)
    ap.add_argument("--skip-install", action="store_true")
    ap.add_argument("--skip-test", action="store_true")
    ap.add_argument("--device", default="cuda", choices=["cuda", "cpu"], help="cpu: for testing this runner only")
    ap.add_argument("--test-args", default="--tiles 4 --epochs-scale 0.03 --steps-scale 0.02")
    ap.add_argument("--seed-args", default="", help="extra v5_check.py arguments (testing only)")
    a = ap.parse_args()
    ROOT = os.path.abspath(a.root)
    for d in ("v5", "logs_v5"):
        os.makedirs(os.path.join(ROOT, d), exist_ok=True)
    os.chdir(HERE)
    py = sys.executable
    say(f"v5.1 runner; hard stop at {time.strftime('%H:%M', time.localtime(T0 + a.hard_min * 60))} "
        f"(+{a.hard_min:.0f} min), no new seed after +{a.budget_min:.0f} min")
    threading.Thread(target=watchdog, args=(a.hard_min * 60,), daemon=True).start()
    threading.Thread(target=tailer, daemon=True).start()

    # 1. packages (bounded, streamed)
    if not a.skip_install:
        say("step 1/5: installing the v4 package versions (usually 3-8 min)")
        code = (f"import sys; sys.path.insert(0, {HERE!r}); import cloud_v4 as CL; "
                f"CL.install(sys.executable, {ROOT!r})")
        rc = run_step("install", [py, "-u", "-c", code], os.path.join(ROOT, "logs_v5", "setup.log"), "[setup]",
                      dict(os.environ, PYTHONUNBUFFERED="1"), a.install_timeout_min * 60)
        if rc != 0:
            pack()
            say(f"STOPPED: package install {'timed out' if rc is None else f'failed (exit {rc})'}. "
                "Check Settings: Accelerator GPU T4 x2 and Internet on; the [setup] lines above say why. Tell Claude.")
            sys.exit(2)
    else:
        say("step 1/5: install skipped")
    # 2. v4 code lock, 3. v5 hashes
    say("step 2/5: checking the v4 code against PREREGISTRATION_v4.sha256")
    CL.check_lock()
    hashes = {f: sha(os.path.join(HERE, f)) for f in V5_FILES}
    with open(os.path.join(ROOT, "v5_hashes.txt"), "w") as fh:
        for f, h in hashes.items():
            fh.write(f"{h}  {f}\n")
    say("step 3/5: v5 files " + "; ".join(f"{f} {h[:16]}" for f, h in hashes.items()))
    # 4. tiny test run (bounded, streamed)
    if not a.skip_test:
        say(f"step 4/5: tiny test run on GPU0 (about 2-4 min, limit {a.test_timeout_min:g} min)")
        shutil.rmtree("/tmp/zt_v5_test", ignore_errors=True)
        cmd = [py, "-u", "v5_check.py", "--seed", "99", "--out", "/tmp/zt_v5_test", "--device", a.device,
               "--ckpt-dir", "/tmp/zt_v5_ckpt/test"] + shlex.split(a.test_args)
        t = time.time()
        rc = run_step("test", cmd, os.path.join(ROOT, "logs_v5", "test_v5.log"), "[test]", CL.env_for(0),
                      a.test_timeout_min * 60)
        ok = rc == 0 and any(not f.endswith(".partial.json") for f in glob.glob("/tmp/zt_v5_test/v5_seed99*.json"))
        shutil.rmtree("/tmp/zt_v5_ckpt/test", ignore_errors=True)
        if not ok:
            pack()
            say(f"STOPPED: the tiny test run {'timed out' if rc is None else f'failed (exit {rc})'}. "
                "The lines above show where; tell Claude.")
            sys.exit(3)
        say(f"tiny test run passed in {time.time() - t:.0f} s")
    else:
        say("step 4/5: test run skipped")
    # 5. seeds
    if a.device == "cuda":
        try:
            ngpu = int(subprocess.run([py, "-c", "import torch; print(torch.cuda.device_count())"],
                                      capture_output=True, text=True, timeout=120).stdout.strip() or "1")
        except (subprocess.TimeoutExpired, ValueError):
            ngpu = 1
    else:
        ngpu = 1
    lists = [[int(s) for s in a.gpu0.split()], [int(s) for s in a.gpu1.split()]]
    if ngpu < 2:
        lists = [[s for pair in itertools.zip_longest(lists[0], lists[1]) for s in pair if s is not None], []]
    say(f"step 5/5: {ngpu} GPU(s); GPU0 seeds {lists[0]}" + (f", GPU1 seeds {lists[1]}" if lists[1] else "")
        + "; each seed takes about 30 min")
    seed_args = shlex.split(a.seed_args)
    threads = []
    for gpu, seeds in enumerate(lists):
        if seeds:
            th = threading.Thread(target=worker, args=(py, a.device, gpu, seeds, a.budget_min * 60, seed_args),
                                  daemon=True)
            th.start()
            threads.append(th)
    last = time.time()
    while any(th.is_alive() for th in threads):
        time.sleep(5)
        if time.time() - last >= 120:
            last = time.time()
            with LOCK:
                run = ", ".join(f"seed {s} on GPU{g} for {(time.time() - t) / 60:.0f} min"
                                for s, (g, t) in sorted(RUNNING.items()))
            size = pack()
            say(f"status: running {run or 'nothing'}; finished {sorted(DONE)}; zip {size / 1e6:.1f} MB")
    STOP.set()
    size = pack()
    say(f"ALL DONE: finished seeds {sorted(DONE)}" + (f", failed {sorted(FAILED)}" if FAILED else "")
        + f"; total {(time.time() - T0) / 60:.0f} min. Download results_v5_kaggle.zip ({size / 1e6:.1f} MB) "
          f"from {ROOT} and give it to Claude.")


if __name__ == "__main__":
    main()
