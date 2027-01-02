# K1 Max runtime build

The binary payloads target the original K1 Max CFS firmware with glibc 2.29, MIPS32r2, o32, 64-bit FPU and NaN 2008. Use a disposable Linux workspace at /tmp/k1-up. The scripts use Debian 13 GCC 14.2 and binutils for mipsel-linux-gnu extracted under gcc/, and the Debian 2.28 mipsel cross headers under old/. The root/ sysroot contains the K1 firmware runtime libraries, including its loader, libgcc, libatomic, libc, zlib, PCRE and libcrypt. No printer libraries are redistributed.

Place the zlib headers and PCRE 8.39 pcre.h.generic as pcre.h under include/. Copy the o32 hard-float stubs header from the old sysroot to include/gnu/stubs-o32_hard_2008.h. Compile init.S and stat.c with cc -c before linking. The startup provides the legacy glibc stdio marker and stat.c supplies the glibc 2.29 stat wrappers.

Use the upstream source archives linked in SOURCES.md. Check the original signatures of Nginx and FFmpeg. For Nginx, run configure.sh after routing the configure probes in auto/feature and auto/types/sizeof through qemu-mipsel -L /tmp/k1-up/root. Build with make -j4 and strip the resulting objs/nginx. Retain the K1 service configuration. The source archive hashes are listed below.

Build x264 with CC=/tmp/k1-up/cc, --host=mipsel-linux-gnu --cross-prefix=mipsel-linux-gnu- --prefix=/tmp/k1-up/x264 --enable-static --disable-cli --disable-asm --disable-opencl --disable-thread. Install it into the staging prefix, then use ff-build.sh. The Timelapse renderer is a GPL build limited to local files, JPEG frames and H.264 MP4.

| Source | SHA-256 |
| --- | --- |
| nginx-1.30.9.tar.gz | ac9d2bdee6da1f98e12eedf25775048dab2ca2253a4979f54f0402eaaf414039 |
| ffmpeg-9.0.3.tar.xz | ca9648b3add91f598ae8fecdddc18d8e58adc210efff22fd14a3ed39664aa7da |
| x264-0480cb05.tar.gz | b336cdb04eeca5d15a53db323bc716fd7a1dae7bf19df0a8a41379d2d65e05d0 |
