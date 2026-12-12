# Puffle3 01.10 v6 • perf/rsx-texture-index

Main 831677f7ac082afafce71f8f77cf52fe27c83609 is the preserved reference.
Its release package compiled with the locked toolchain. Runtime unverified.
Baseline PS3 ELF SHA256 33f9c755c5f31532928426a22a34c93794a617eef3eaff81e7dd021ade9ca929.
The original renderer scales poorly on cache hits in a dense mock scene.
Physical v5 VM, GC and software mask costs remain unresolved. No release.
First verified Drive checkpoint 01-baseline.tar.gz. See source/docs/BUILD_CURRENT.md.
From source run scripts/test-portable.sh then taskset -c 2 python3 scripts/benchmark-textures.py 831677f.
Next test indexed bitmap and transient lookups and compare command streams.
Bitmap index prototype uses 1792 bytes. Seven paired micro runs in first.json. Small sets need follow-up. Verified Drive checkpoint 02-native.tar.gz.
