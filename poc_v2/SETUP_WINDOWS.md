# Running PoC v4 seeds on a Windows PC with an NVIDIA GPU

You need an RTX 40- or 50-series card (8 GB of graphics memory or more), 16 GB of RAM, about 10 GB of free disk, and the latest NVIDIA driver.

## 1. Copy and unpack

Copy `zt_maof_v4_bundle.zip` to the PC. Right-click it, choose Extract All, and extract to `C:\zt`. You get `C:\zt\zt_maof_v4`.

## 2. Python

Install Python 3.11 (64-bit) from python.org. On the first installer screen, tick "Add python.exe to PATH".

## 3. Packages (PowerShell, about 10 minutes)

```powershell
cd C:\zt\zt_maof_v4
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install torch==2.14.1 torchvision==0.29.1 --index-url https://download.pytorch.org/whl/cu130
.\.venv\Scripts\python -m pip install timm==1.0.30 rasterio scikit-learn scipy networkx tifffile
.\.venv\Scripts\python -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

The last line must print `True` and the card's name. If pip cannot find torch 2.14.1 for cu130, use the newest build instead:

```powershell
.\.venv\Scripts\python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
```

## 4. Run the pre-registered seeds

```powershell
.\.venv\Scripts\python run_v4_queue.py --device cuda --prereg
```

It checks the code against the pre-registration lock, then runs seeds 39, 38, 37, ... one after another (the Mac takes them from 20 upward, so the two never collide). Progress is written to `logs\v4_seed39.log` and so on; the first seed shows how fast the card is. Keep the PC plugged in and awake (Settings, System, Power: sleep Never). If anything stops it, run the same command again; finished seeds and stages are kept. Leave it running until the cutoff, 10 Oct 2026 12:00 IST. Seeds unfinished at the cutoff are not used.

## 5. Send the results back

```powershell
Compress-Archive -Force -Path results_v4\*.json, results_v4\votes_v4_*.npz, logs\v4_seed*.log -DestinationPath results_gpu.zip
```

Put `results_gpu.zip` into `poc_v2` on the Mac (or attach it in the chat).
