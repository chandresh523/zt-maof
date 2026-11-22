# Running PoC v4 seeds on a second Mac

Any Apple-silicon Mac (M1 or later), 16 GB of memory or more, about 8 GB of free disk, internet for the first setup.

1. Copy `zt_maof_v4_bundle.zip` to the second Mac (AirDrop or a USB drive) and double-click it. You get a folder `zt_maof_v4`; move it to your home folder.
2. Open Terminal and run:

```
cd ~/zt_maof_v4
bash start_second_mac.sh
```

The first run installs Python 3.11.16 and the same package versions as the first Mac (5-10 minutes). It checks the code against the pre-registration lock, then the Apple GPU (2 minutes), and then the hybrid mode once (3 minutes). After that it runs seeds 39, 38, 37, ... one after another. The first Mac counts upward from 20, so the two machines meet in the middle.

3. Keep the Mac plugged in with the lid open. Ctrl-C stops it; the same command resumes it.
4. At the cutoff, **10 Oct 2026, 12:00 IST**, press Ctrl-C and run:

```
bash start_second_mac.sh pack
```

Copy `results_second_mac.zip` into the `poc_v2` folder on the first Mac and tell Claude. Seeds that finish after the cutoff are not used. If a seed finishes on both Macs, the first Mac's copy is used.
