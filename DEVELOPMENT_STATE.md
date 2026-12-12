# Puffle3 development • 2026-12-12

## Recovery

- Preserved reference main 831677f7ac082afafce71f8f77cf52fe27c83609, 01.10 v6. No stable promotion.
- Experimental branch perf/rsx-texture-index. Latest successful native code 281ca55 (audio.elf). Built release configuration, RFLP00001 unchanged. Tested under RPCS3 only. No release approval.
- Latest verified recovery before this commit is 14-repeat.tar.gz. Prefer the most recent verified manifest in private recovery storage.
- Extract the final checkpoint, then run git clone -b perf/rsx-texture-index Puffle3.bundle p and git -C p fsck --full. Compare git -C p rev-parse HEAD to the manifest. The bundle includes main. Alternatively fetch the branch from https://github.com/trashy12-boop/Puffle3.git.

## Results

See source/validation/texture-index for raw paired samples. Linux x86_64 VM, GCC 14.2 -O2, Rust 1.99.1, PPU GCC 13.2.0 -O2 -mcpu=cell. No physical GPU exposed. The RSX probe hashes commands then also rasterizes in software. Its host cost includes both. Neither reciprocal host timings nor old physical v5 logs establish current gameplay FPS.

- c5bd47a and b07226a replace linear searches with bounded chains, retaining full key checks, revision validation and fenced compaction. Extra static arrays total 2176 bytes. Seven alternating paired runs in paired.json. Median CPU ns/draw at 384 persistent textures fell 88.683 to 33.963, at 128 temporary textures 52.350 to 33.487. One persistent texture worsened 25.473 to 26.818. An unconditional slot-zero check hurt the 16-texture case by 7.01% and was discarded (third.json). Index-only full replay changes were small, including a 2.43% slowdown on grid16. Keep experimental.
- c9cf3a7 adds guarded opaque copies for in-bounds integer translations without masks or color changes. Remaining cases keep tiny-skia. This only accelerates the software path. Five pairs per SWF, alternating order, discard first ten timings per run, compare every RSX record and software images every 30 frames and last. Median of run mean render times, ms.

| Synthetic workload | Frames/run | Reference | Combined | Time saved |
| --- | ---: | ---: | ---: | ---: |
| Interactive |160|0.01516|0.01531|−0.96%|
| Tone |160|0.01198|0.01201|−0.30%|
| Grid 16 |160|4.557|2.746|39.75%|
| Grid 128 |160|5.125|1.985|61.27%|
| Grid 384 |160|5.361|2.029|62.14%|
| Software, opaque |1200|2.865|0.349|87.84%|
| Software, half translucent |1200|2.871|1.664|42.04%|

The grids place 768 eight-pixel-square sprites. A multiply blend forces software fallback on the last two workloads. This measures parity with existing behavior, including existing limitations in advanced blending. The median p99 of summed host logic/render/audio work fell from 3.396 to 0.453 ms and 3.320 to 2.725 ms respectively. Peak Linux child RSS across these fallback runs was 28260 KiB. No sampled mismatches or replay crashes. 25 Rust tests passed with one explicitly ignored benchmark, seven portable checks and seven Python tests passed. ASan/UBSan passed the index regression harness with leak checks disabled because LeakSanitizer could not run under tracing. No inference about GPU presentation, audio fidelity, load time, shader compilation, thermals, VRAM or sustained gameplay.

## Resume

Use separate fresh reference and candidate checkouts. In each run the following from source, sharing one verified tool installation. Bootstrap once. Use different absolute output paths for the host binaries. See docs/BUILD_CURRENT.md and scripts/toolchain-lock.json. The current patch chain ends at 11.

```sh
python3 scripts/bootstrap-linux.py /absolute/tools
. /absolute/tools/env.sh
export CARGO_NET_GIT_FETCH_WITH_CLI=true
scripts/get-ruffle.sh
scripts/test-portable.sh
python3 -m unittest discover -s tests
features=host-rsx-probe,profile-vm,path-snapshots,avm1-fast-paths
cargo test --locked --release --manifest-path player/Cargo.toml --features "$features" -- --test-threads=1
cargo build --locked --release --manifest-path player/Cargo.toml --example benchmark --features "$features"
cp player/target/release/examples/benchmark /absolute/output-for-this-revision
scripts/build-puffle.sh release
sha256sum build/*.elf build/*.pkg
```

In candidate source with compilers stopped, substitute an available single CPU if needed.

```sh
taskset -c 2 python3 scripts/benchmark-textures.py 831677f >paired.json
taskset -c 2 python3 scripts/replay-textures.py /absolute/ref /absolute/candidate >sprites.json
taskset -c 2 python3 scripts/replay-textures.py /absolute/ref /absolute/candidate --frames 1200 --fallback-only >fallback.json
```

For native validation follow docs/BENCHMARKING.md with prepared local RPCS3 firmware, identical settings, inputs, state, graphics and cache warmth. The benchmark-enable marker writes benchmark-frames.csv. Review screenshots and alignment, exclude menus and pauses. Use one reviewed scene per invocation. Low FPS equals reciprocal mean of slowest 1% or 0.1% of draw intervals, rounded up. Over 62.5 ms counts intervals exceeding two 32 Hz periods. These are CPU draw completions before present.

```sh
python3 scripts/summarize-draws.py --start 100 --frames 3000 --base a1.csv a2.csv a3.csv --candidate b1.csv b2.csv b3.csv
```

Next profile real AVM1 VM/GC, mask fallback frequency and the proportion of eligible sprites. Test small texture sets on PPE before retaining the index. Validate moving scenes and blended edges on console. No matching firmware installation, RPCS3, game route or GPU here. No stable merge or tag until representative evidence clears the release criteria. Keep local games, firmware and secrets outside archives.

Reference study used RPCS3 RSX/Common/texture_cache.h, PR 16350 and issue 19625 for invalidation and regression risks. No RPCS3 code imported.

## RPCS3 follow-up, 2026-12-12

Supersedes the missing-runtime note above. RPCS3 0.0.44-20769 (33afa21f),
official PS3 4.93 firmware and stock Debian 13 Xvfb/xdotool packages were
saved separately in the private development tools folder. Restore both PUP
parts with sh restaurar.sh and SHA256SUMS. Installation succeeded via
--installfw. Use a private XDG config/cache, DISPLAY on Xvfb 1280x720x24,
LIBGL_ALWAYS_SOFTWARE=1 and QT_X11_NO_MITSHM=1. Use one persistent shell
for the display, RPCS3 and xdotool. Use OpenGL (Mesa llvmpipe LLVM 19),
four LLVM compilation threads, --no-gui and an isolated game directory with
one SWF at a time. Enable the benchmark marker. Wait for main menu ready,
focus the window then hold keyboard X for 350 ms. Avoid running a second
instance while the firmware installer compiles modules. A clean restart
after closing the welcome window restored keyboard pad input.

Native candidate ELF SHA256 859e5bbaacc70cddfbc520772fcd0e8e84d903c9207fee9a2e90f060f1579b7f.
One smoke launch each. Super Mario 63 reached START, A Koopa's Revenge and
The Right Mix reached menus, Bullet Bill showed its opening. Puffle browser
glyphs appeared as blocks and Mario showed black gaps in the intro.
The audio device failed to open. No claim about gameplay performance.
All four also passed three matched Linux host pairs at 180 startup frames
with matching sampled RGBA and command hashes, while RPCS3 compiled in
parallel. Do not use those timings for release decisions. No games in backup.
Next isolate glyph/texture errors, then run serial warmed gameplay with
matched main and experimental executables. Last verified prior archive
06-recovery.tar.gz. No change to native build or stable branch.

## Vulkan and tutorial calibration

Previous verified checkpoint 07-RPCS3.tar.gz. The original route-tutorial.json
can leave the first tutorial panel open even when the HUD is present. Exclude
that run from gameplay comparisons. Measured 608 draw intervals behind the
dialog, 13.11/s on candidate, not moving gameplay.

Debian 13 mesa-vulkan-drivers with lavapipe, VK_ICD_FILENAMES pointing at
lvp_icd.json, Vulkan, Shader Mode numeric 0 (legacy single-threaded),
2 shader threads and 4 LLVM threads boot successfully. Async shader
interpreter exceeded 9 GB in one startup. Runner now checks the RPCS3
performance sensor independently of procfs and allows the browser to paint.
The packaged DejaVuSans.ttf must also be staged in the title's USRDIR/ui
under dev_hdd0/game/RFLP00001 for standalone ELF testing. Text is visible
with this setup. PulseAudio loopback with a 48 kHz stereo null sink and
parec monitor has nonzero samples. No physical audio output was tested.
Rebuilt 831677f reference ELF ef7007be543e6071c887244829d85f3f0f5521b4e591b26db44e4ba67643218c
in separate original worktree. Compare with c9cf3a7 ELF 859e5bbaacc70cddfbc520772fcd0e8e84d903c9207fee9a2e90f060f1579b7f.
Next explicitly dismiss the dialog with Circle (keyboard c, guest Z).
Review intermediate screenshots and compare marked intervals only.

## Experiment after Vulkan calibration

Verified Drive recovery archive 08-vulkan.tar.gz contains the two native ELFs.
The original automated tutorial test could remain on a help overlay.
route-motion.json sends guest key 90 down and up after HUD detection and
waits for acknowledgment, then runs three timed segments. Review dismissal,
coin count and movement captures. Do not use the manually steered calibration
run (base1). Intervals are wall-time based and may traverse different positions.

New opt-in experiment only: RP_EXTRA_PLAYER_FEATURES=pressure-headroom
scripts/build-puffle.sh release. The baseline calibration logged 143 forced
collections with median duration 51.65 ms across the launch. Try 7 MiB growth
instead of 4 MiB after a collection leaves 96 to below 104 MiB of live Rust
allocations, only when the C arena reports at least 16 MiB free. Bound this
extra allowance by 108 MiB, keep the original emergency and cache-trim paths.
Aggregate free bytes do not guarantee contiguous space. Check failures,
draw gaps and heap peaks before accepting. No change to default GC settings.
The experiment compiled to ELF aa4a433edd0b77bf3a8928756fcafd14df14267389b8b9cce67c3237c5eaf23d.
26 Rust tests passed with one ignored benchmark, plus 7 portable and 8 Python tests.

## Audio lifecycle

Previous verified recovery 09-headroom.tar.gz. RPCS3 on trial.elf reported
CELL_AUDIO_ERROR_PORT_NOT_RUN on initial movie load. The initial reset
unconditionally stopped an idle port. Reset and shutdown now share the
pause guard. A failed start or stop keeps the previous state, and reset
never clears an active buffer. Native PPU disassembly confirms the portable
sequentially consistent fence still emits hwsync in rp_audio_pump.
All eight portable tests pass, including simulated failure and retry.
Default-feature release rebuilt as audio.elf with SHA256
f709df4a977eb3c4c257e4f2b7462efd4c8422fc4d91728b5fafcb82f2a5eb84.
Verify with RPCS3 and PulseAudio monitor before accepting. Do not mix its
measurements with the earlier timing arms or the optional GC experiment.

## Native movement analysis

Verified prior checkpoint 10-audio.tar.gz. From source, call
python3 scripts/summarize-motion.py validation/sm63-exclusive/route-motion.json /path/to/base2 /path/to/trial1
on native runner folders. Use a matching scenario, default warm settings and
the same --state-template from scripts/make-sm63-benchmark-state.py.
ELF hashes identify build arms. Runner source_commit identifies the checkout
when launching and can differ from the compiled revision. Ignore base1
(manual inputs) and vk3 (dialog). Validate movement by checking dismissed,
Right and Left screenshots in each segment. The summary rejects timing
discontinuities, extra input acknowledgments, truncated captures, changed
movie/route/RPCS3/config files and differing starting profiles.
Use the original frame CSV for each run. Only count gaps whose endpoints
are inside a movement window. Report 1% low as reciprocal mean of the
slowest ceil(0.01*N) gaps. Withhold 0.1% below 1000 complete samples.
Pressure totals include initialization and menu time. Trials are unpaced
by any host benchmarking code but the PS3 player retains its native pacing.

## Verification under RPCS3

Each pre-fix launch (base2, trial1, gc1) logged one idle-port error. Three separate
post-fix starts (sound1 through sound3) each logged one port start, zero
CELL_AUDIO_ERROR_PORT_NOT_RUN errors, nonzero guest PCM and nonzero samples
at the isolated 48 kHz stereo PulseAudio monitor. See source/validation/sm63-exclusive/audio-startup.json.
These are startup probes only. First launch included JIT warmup. Different capture
lengths make RMS incomparable. Check clipping, prolonged playback, resets and
real PS3 output separately. Monitor peaks reached absolute 32768 in movement runs.
From the recovery archive follow RESUME.md, then run bash run sound4 audio sound.json
from emu with an unused output name. The runner terminates RPCS3 after capture.

First three movement windows per ELF reviewed visually. base2 13.55 FPS,
trial1 12.52, gc1 13.52. Keep pressure-headroom opt-in pending fresh launches.
No stable changes. Different menu waits, wall-clock input positions, cache state
and concurrent checkpoint activity may affect single-run results.

## Rejecting false movement captures

Latest verified checkpoint 12-audio-verified.tar.gz. The second gc launch
(gc2) acknowledged every input but the tutorial remained visible throughout.
Discard it. summarize-motion.py now checks the dark fraction in the center
of 13 screenshots for this exact route at 1280x720. It saves aggregate
fractions with the timing capture digest for recovery without screenshots.
A passed check still requires manual displacement review. Older archives
without the images or matching scene records need new captures for pooling.
Use --pool with three or more reviewed launches of one ELF. Duplicate capture
hashes, missing inputs, different configurations or mixed ELFs are rejected.
The 0.1% low can depend on just two frames even with three runs.

## Current decision after three accepted launches per arm

See source/validation/sm63-exclusive/motion-results.json. Native PPU ELFs
under RPCS3 0.0.44-20769 with 4.93 firmware, Vulkan lavapipe on virtualized
x86-64. Super Mario 63 only. Three movement windows per launch. Reviewed
displacement in all six accepted launches. Excluded gc2, base4 and gc4 for
visible modal overlays. trial1 (c9cf3a7) is exploratory only, 12.52 FPS in
one launch. It is excluded from both pooled summaries.

| Guest draw measure | main 831677f | 926360f with pressure-headroom |
| --- | ---: | ---: |
| Complete movement gaps | 1577 | 1547 |
| Mean draw FPS | 13.335 | 13.300 |
| Median FPS | 14.178 | 13.759 |
| 1% low FPS | 7.115 | 8.067 |
| 0.1% low FPS (two intervals only) | 5.606 | 6.775 |
| Median gap ms | 70.532 | 72.678 |
| p99 gap ms | 122.319 | 112.703 |
| Gaps over 100 ms | 8.117% | 4.202% |
| Forced GC calls across launches | 406 | 74 |
| Forced GC time across launches, s | 21.922 | 3.755 |
| Highest sampled C allocation, KiB | 170717 | 174957 |

These timings include capture overhead. RPCS3 CPU and memory fields include
menus and first-use compilation in gc1. Different wall times, guest positions,
shared host load and a checkpoint during the initial baseline limit precision.
The experiment includes prior texture changes so this comparison cannot
isolate the GC effect. No detected motion draw failures. No validation of
long sessions, GPU presentation, real console memory margins or audio quality.
Keep GC disabled by default. The mean changed by -0.26%, 1% low by +13.39%.
No release or stable merge. Eight portable and twelve Python checks passed.

After cloning the recovery bundle as p, run the following from archive root.

```sh
python3 report.py base2 base3 base5 gc1 gc3 gc5
git -C p diff --exit-code -- source/validation/sm63-exclusive/motion-results.json
python3 audio-check.py | diff - p/source/validation/sm63-exclusive/audio-startup.json
cd p/source
scripts/test-portable.sh
python3 -m unittest discover -s tests
```

Next build two otherwise identical ELFs from 281ca55 with and without
pressure-headroom. Prime both caches, alternate order and check C arena
fragmentation during sustained play. Calibrate a fresh route with a longer
pre-dismissal wait on both arms. Profile AVM1 logic against render time,
then repeat with a second game before considering any promotion.

## Same-code GC isolation

Verified previous checkpoint 15-movement.tar.gz. The updated route-settled.json
extends the fixed tutorial wait from 12 to 18 seconds for both variants.
Never pool across route hashes. Default audio.elf and pressure-headroom
relax.elf share the post-audio-fix sources. The latter built from f3fca53
with RP_EXTRA_PLAYER_FEATURES=pressure-headroom scripts/build-puffle.sh release.
SHA256 9b2e9d4a3b8be021013f179c62ce35ef69111f27e850e700048f17c279181fcd.
Use bash settled audio1 relax1 relax2 audio2 audio3 relax3 in the recovered
emu folder with unused names and both caches primed. Inspect each scene.
Results pending. Stable branch unchanged.

## AVM1 lookup experiment

Most recent recovery confirmed before this change is 16-settled.tar.gz.
A native-host profile of 3400 replay frames sampled 14198 instruction
pointers. The host RSX command recorder alone accounted for 38% of samples,
so this cannot estimate console speed. Among AVM1 symbols, interpreter
execution and property map lookup were prominent. The last 600 frames
averaged 27810 opcodes and 6876 gets per simulation frame.
Patch 12 adds an opt-in single-lookup feature. Avoid probing an absent name
again for a getter and then a stored value. Keep virtual properties and super
on the previous path. Preserve display properties, child names, depth and
__resolve ordering. No long-lived cache or GPU change.

Build the host benchmark twice with --features
host-rsx-probe,profile-vm,path-snapshots,avm1-fast-paths and then the same
plus ,single-lookup (see scripts/build-host-benchmarks.sh). Run
scripts/compare-avm1-fast-paths.py BASE CANDIDATE OUT. All 51 traces agreed.
watch_virtual_property and string_paths_reference_launder differ from upstream
in both arms. Pending timed replay, PS3 build and native validation.
Do not accept audio1 in the GC series. The tutorial remained open and a
host compiler overlapped the capture.

Native opt-in lookup.elf compiled with RP_EXTRA_PLAYER_FEATURES=single-lookup
scripts/build-puffle.sh release from cb63175, hash
24bf30aca2e76bbd82808f521d0e83a0ae2fcd5fd4acaac61d12526ba4642d99.
26 Rust tests passed with one ignored benchmark. 13 Python tests passed.
Use scripts/compare-motion.py ROUTE --reference A B C --candidate D E F
on reviewed movement folders. It also checks across groups for duplicate
CSVs, unmatched initial profiles and route, configuration or emulator
differences. No inference about physical GPU or console performance.

## Fixed-clock AVM1 replay

Previous recovery 18-isolation.tar.gz. Ran python3 scripts/benchmark-avm1.py
GAME BASE CANDIDATE OUTPUT --pairs 3, alternating order, 3400 frames each.
See source/validation/sm63-exclusive/lookup-host.json. The 10200 paired
VM rows (counts), RSX submission records and 345 sampled RGBA comparisons
matched exactly. Median per-run mean moving logic went from 5.591 to
5.263 ms (-5.87%), VM from 3473 to 3350 us (-3.52%), total host work
29.792 to 29.169 ms (-2.09%). The third pair barely changed logic and
the VM was slower. Castle intro and tutorial logic medians rose 9.52%
and 2.85% respectively. The host benchmark includes a software reference
and a command recorder. These results do not predict delivered FPS.
Keep disabled pending PS3 validation. No user-facing package.

## Isolated GC comparison with corrected audio

Verified prior archive 19-host.tar.gz. Use the recovered archive root.

```sh
python3 p/source/scripts/compare-motion.py p/source/validation/sm63-exclusive/route-settled.json --reference emu/audio2 emu/audio5 emu/audio7 --candidate emu/relax1 emu/relax2 emu/relax3
```

See settled-gc.json in source/validation/sm63-exclusive. Three accepted
launches per arm, reviewed manually. The longer wait did not fix all
navigation failures. audio1/3/4/6 stayed at the sign, exclude them.
RPCS3 Vulkan CPU rendering, identical input hashes, profile and scenario.
Host compilation during the menus of relax1 and relax2 finished before
their timed movement. Ignore full-launch CPU percentages for comparisons.
The test order was affected by rejected sessions. Input is wall-clock
based and the exact route varies.

| Guest movement | post-audio default | plus pressure-headroom |
| --- | ---: | ---: |
| gaps | 1440 | 1492 |
| average FPS | 12.800 | 13.522 |
| median FPS | 13.703 | 13.806 |
| 1% low FPS | 5.864 | 7.921 |
| p99 ms | 150.096 | 118.012 |
| gaps >100 ms | 11.04% | 2.82% |
| peak C allocated KiB | 172528 | 173564 |
| forced GC events, entire launches | 422 | 72 |

Average +5.65%, 1% low +35.07%. All six showed nonzero PCM and zero
reported motion draw failures and idle-port errors. The 0.1% lows use
only two intervals per arm. This is one game against a development
control. The older comparison vs main on a different route only gained
13.39% in 1% low. Keep disabled until confirmed on matched main, other
games and sustained low-memory testing. No physical PS3 assessment.
