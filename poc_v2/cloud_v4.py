#!/usr/bin/env python3
"""cloud_v4.py -- PoC v4 seeds on Kaggle or Colab GPUs (amendment 5).  Run from the unpacked bundle.

    python cloud_v4.py --platform kaggle --root /kaggle/working --gpu0 "28 29 30" --gpu1 "33 32 31"
    python cloud_v4.py --platform colab --root /content/drive/MyDrive/zt_v4 --gpu0 "25 26 27"

1. installs the first Mac's package versions (torch 2.14.1 built for the driver's CUDA version; if no
   such build exists, the platform's own torch, recorded in pip_freeze.txt and in every result file);
2. checks the code against PREREGISTRATION_v4.sha256;
3. a tiny run on the GPU must pass (2-5 min, once per --root);
4. one worker per GPU runs its seeds with the pre-registered CUDA protocol: run_v4.py --device cuda
   --eval-device same --craft-batch 256, with VIT and PROTOCOL_ARGS from PREREGISTRATION_v4.md.
   Results, model checkpoints and finished stages go to <root>/results_v4, so a rerun resumes;
5. starts no seed after --budget-h hours, stops at --hard-h hours, and writes <root>/results_<platform>.zip
   (result files, votes, device markers, logs) -- the file to copy to the first Mac."""
import argparse
import glob
import hashlib
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
PINNED = ["timm==1.0.30", "scikit-learn==1.9.1", "scipy==1.17.1", "numpy==2.4.6", "networkx==3.6.1",
          "tifffile==2026.3.3", "rasterio==1.4.4", "huggingface_hub==2.1.1", "safetensors==0.8.0", "pyyaml==6.0.3"]
T0 = time.time()


def say(*a):
    print(time.strftime("[%H:%M:%S]"), *a, flush=True)


def sh(cmd, **kw):
    say("+", cmd if isinstance(cmd, str) else " ".join(cmd))
    return subprocess.call(cmd, shell=isinstance(cmd, str), **kw)


def install(py, root):
    out = subprocess.run(["nvidia-smi"], capture_output=True, text=True).stdout
    m = re.search(r"CUDA Version:\s*([0-9]+)\.([0-9]+)", out)
    if not m:
        sys.exit("No NVIDIA GPU here: choose a GPU accelerator/runtime and run again.")
    cuda = int(m.group(1)) * 10 + int(m.group(2))
    say(f"driver supports CUDA {cuda / 10:.1f}; GPUs: {len(re.findall(r'^GPU [0-9]', subprocess.run(['nvidia-smi', '-L'], capture_output=True, text=True).stdout, re.M))}")
    ok = False
    for tag, need in (("cu130", 130), ("cu128", 128), ("cu126", 126)):
        if cuda >= need and sh(f"{py} -m pip install -q torch==2.14.1 torchvision==0.29.1 "
                               f"--index-url https://download.pytorch.org/whl/{tag}") == 0:
            ok = True
            break
    if not ok:
        say("torch 2.14.1 is not available for this driver: keeping the platform's torch (recorded)")
    if sh(f"{py} -m pip install -q " + " ".join(PINNED)) != 0:
        say("some pinned versions are unavailable here: installing the newest instead (recorded)")
        if sh(f"{py} -m pip install -q " + " ".join(p.split("==")[0] for p in PINNED)) != 0:
            sys.exit("package installation failed")
    with open(os.path.join(root, "pip_freeze.txt"), "w") as f:
        f.write(subprocess.run([py, "-m", "pip", "freeze"], capture_output=True, text=True).stdout)
    chk = subprocess.run([py, "-c", "import torch, timm, sklearn, rasterio; print(torch.__version__, "
                          "torch.cuda.is_available(), torch.cuda.device_count(), timm.__version__, sklearn.__version__)"],
                         capture_output=True, text=True)
    say("versions:", chk.stdout.strip() or chk.stderr[-500:])
    if "True" not in chk.stdout:
        sys.exit("torch cannot see the GPU")


def check_lock():
    bad = []
    for line in open(os.path.join(HERE, "PREREGISTRATION_v4.sha256"), encoding="utf-8"):
        h, f = line.split()
        if hashlib.sha256(open(os.path.join(HERE, f), "rb").read()).hexdigest() != h:
            bad.append(f)
    if bad:
        sys.exit("Code differs from the pre-registered version: " + ", ".join(bad))
    txt = open(os.path.join(HERE, "PREREGISTRATION_v4.md"), encoding="utf-8").read()
    vit = re.search(r"^VIT=(.*)$", txt, re.M).group(1).strip()
    proto = re.search(r"^PROTOCOL_ARGS=(.*)$", txt, re.M).group(1).strip()
    say(f"pre-registered code verified; VIT={vit}; PROTOCOL_ARGS={proto}")
    return vit, proto


def link_outputs(root):
    """results_v4 and logs live under the persistent --root, so a rerun resumes and outputs survive."""
    for name in ("results_v4", "logs"):
        dst = os.path.join(root, name)
        os.makedirs(dst, exist_ok=True)
        p = os.path.join(HERE, name)
        if os.path.islink(p):
            if os.path.realpath(p) == os.path.realpath(dst):
                continue
            os.unlink(p)
        elif os.path.exists(p):
            os.rename(p, p + "_bundle")
        os.symlink(dst, p)


def env_for(gpu):
    return dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu), OMP_NUM_THREADS="2", PYTHONUNBUFFERED="1",
                TORCH_HOME=os.path.join(HERE, "models", "torch"), HF_HOME=os.path.join(HERE, "models", "hf"),
                HF_HUB_OFFLINE="1")


def smoke(py, root, tmp):
    mark = os.path.join(root, "smoke_cuda_passed.txt")
    if os.path.exists(mark):
        say("tiny GPU run already passed earlier")
        return
    out = os.path.join(tmp, "smoke_cuda")
    cmd = [py, "run_v4.py", "--seed", "99", "--device", "cuda", "--eval-device", "same", "--craft-batch", "256",
           "--tiles", "4", "--epochs-scale", "0.03", "--steps", "2", "--coal-steps", "2", "--select-steps", "1",
           "--coal-tiles", "2", "--select-tiles", "2", "--subset-tiles", "2", "--acc-floor", "0", "--out", out]
    t = time.time()
    with open(os.path.join(root, "logs", "smoke_cuda.log"), "w") as lf:
        rc = subprocess.call(cmd, cwd=HERE, stdout=lf, stderr=subprocess.STDOUT, env=env_for(0))
    if rc != 0 or not os.path.exists(os.path.join(out, "seed99_smoke4_v4.json")):
        sys.exit(f"tiny GPU run FAILED (exit {rc}); see {root}/logs/smoke_cuda.log and tell Claude")
    open(mark, "w").write(time.ctime() + "\n")
    say(f"tiny GPU run passed in {time.time() - t:.0f} s")


def worker(py, gpu, seeds, vit, proto, budget, hard, procs, done):
    for s in seeds:
        res = os.path.join(HERE, "results_v4", f"seed{s}_v4.json")
        if os.path.exists(res):
            say(f"GPU{gpu}: seed {s} already finished")
            continue
        if time.time() - T0 > budget * 3600:
            say(f"GPU{gpu}: time budget reached, not starting seed {s}")
            break
        cmd = [py, "run_v4.py", "--seed", str(s), "--device", "cuda", "--vit", vit, "--eval-device", "same",
               "--craft-batch", "256"] + proto.split()
        say(f"GPU{gpu}: seed {s} started")
        t = time.time()
        with open(os.path.join(HERE, "logs", f"v4_seed{s}.log"), "a") as lf:
            lf.write(f"=== start {time.ctime()} on cuda (cloud_v4, GPU{gpu}): {' '.join(cmd)}\n")
            lf.flush()
            p = subprocess.Popen(cmd, cwd=HERE, stdout=lf, stderr=subprocess.STDOUT, env=env_for(gpu))
            procs[gpu] = p
            while True:
                try:
                    p.wait(timeout=20)
                    break
                except subprocess.TimeoutExpired:
                    if time.time() - T0 > hard * 3600:
                        p.terminate()
                        time.sleep(10)
                        p.kill()
                        say(f"GPU{gpu}: hard stop during seed {s}; its finished stages are saved")
                        return
        if p.returncode == 0 and os.path.exists(res):
            done.append(s)
            say(f"GPU{gpu}: seed {s} finished in {(time.time() - t) / 60:.0f} min")
        else:
            say(f"GPU{gpu}: seed {s} FAILED (exit {p.returncode}); see logs/v4_seed{s}.log. Moving on.")


def pack(root, platform):
    z = os.path.join(root, f"results_{platform}.zip")
    pats = ["results_v4/seed*_v4.json", "results_v4/votes_v4_seed*.npz", "results_v4/partial/device_seed*.txt",
            "logs/v4_seed*.log", "logs/smoke_cuda.log", "pip_freeze.txt", "smoke_cuda_passed.txt"]
    with zipfile.ZipFile(z + ".tmp", "w", zipfile.ZIP_DEFLATED) as zf:
        for pat in pats:
            for f in sorted(glob.glob(os.path.join(root, pat))):
                zf.write(f, arcname=os.path.relpath(f, root))
    os.replace(z + ".tmp", z)
    say(f"wrote {z} ({os.path.getsize(z) / 1e6:.1f} MB): copy it into poc_v2 on the first Mac and tell Claude")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--platform", required=True, choices=["kaggle", "colab"])
    ap.add_argument("--root", required=True, help="persistent folder for results, checkpoints and logs")
    ap.add_argument("--gpu0", default="", help='seeds for the first GPU, e.g. "28 29 30"')
    ap.add_argument("--gpu1", default="", help="seeds for the second GPU (run after gpu0 if there is one GPU)")
    ap.add_argument("--budget-h", type=float, default=None, help="start no seed after this many hours")
    ap.add_argument("--hard-h", type=float, default=None, help="stop everything after this many hours")
    ap.add_argument("--skip-install", action="store_true")
    a = ap.parse_args()
    budget = a.budget_h if a.budget_h is not None else (9.5 if a.platform == "kaggle" else 20.0)
    hard = a.hard_h if a.hard_h is not None else (11.4 if a.platform == "kaggle" else 23.5)
    os.makedirs(a.root, exist_ok=True)
    os.chdir(HERE)
    py = sys.executable
    tmp = "/tmp/zt_tmp"
    os.makedirs(tmp, exist_ok=True)
    if not a.skip_install:
        install(py, a.root)
    vit, proto = check_lock()
    link_outputs(a.root)
    smoke(py, a.root, tmp)
    ngpu = int(subprocess.run([py, "-c", "import torch; print(torch.cuda.device_count())"],
                              capture_output=True, text=True).stdout.strip() or "1")
    lists = [[int(s) for s in a.gpu0.split()], [int(s) for s in a.gpu1.split()]]
    if ngpu < 2:
        lists = [lists[0] + lists[1], []]
    say(f"{ngpu} GPU(s); seeds: GPU0 {lists[0]}" + (f", GPU1 {lists[1]}" if lists[1] else "")
        + f"; no new seed after {budget} h, stop at {hard} h")
    procs, done, threads = {}, [], []
    for gpu, seeds in enumerate(lists):
        if seeds:
            th = threading.Thread(target=worker, args=(py, gpu, seeds, vit, proto, budget, hard, procs, done))
            th.start()
            threads.append(th)
    last = 0
    while any(th.is_alive() for th in threads):
        for th in threads:
            th.join(timeout=10)
        if any(th.is_alive() for th in threads) and time.time() - last > 900:                                    # a progress line every 15 minutes
            last = time.time()
            for gpu, p in procs.items():
                if p.poll() is None:
                    logs = sorted(glob.glob(os.path.join(HERE, "logs", "v4_seed*.log")), key=os.path.getmtime)
                    tail = open(logs[-1]).read().strip().splitlines()[-1][:110] if logs else ""
                    say(f"GPU{gpu} running; latest log line: {tail}")
            pack(a.root, a.platform)
    pack(a.root, a.platform)
    say(f"finished seeds this session: {sorted(done)}; total {(time.time() - T0) / 3600:.1f} h")


if __name__ == "__main__":
    main()
