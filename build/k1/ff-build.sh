#!/bin/bash
set -e
cd /tmp/k1-up/ffmpeg-9.0.3
export PATH=/tmp/k1-up/gcc/usr/bin:$PATH
export LD_LIBRARY_PATH=/tmp/k1-up/gcc/usr/lib/x86_64-linux-gnu
export PKG_CONFIG_PATH=/tmp/k1-up/x264/lib/pkgconfig
./configure --enable-cross-compile --arch=mipsel --cpu=mips32r2 --target-os=linux --cross-prefix=mipsel-linux-gnu- --cc=/tmp/k1-up/cc --disable-asm --disable-mipsdsp --disable-mipsdspr2 --disable-mipsfpu --disable-doc --disable-debug --disable-network --disable-autodetect --disable-everything --disable-ffprobe --disable-ffplay --enable-gpl --enable-libx264 --enable-pthreads --enable-protocol=file,pipe --enable-demuxer=image2,mjpeg,mov --enable-muxer=mp4,null,image2 --enable-decoder=mjpeg,h264 --enable-encoder=libx264,mjpeg,wrapped_avframe --enable-parser=mjpeg,h264 --enable-filter=scale,format,hflip,vflip,transpose,fps,trim,buffer,buffersink,setsar,setpts --enable-swscale --enable-avfilter --enable-avformat --enable-avcodec --enable-small --enable-zlib --extra-cflags='-D_FILE_OFFSET_BITS=64 -Wno-error' --extra-ldflags='-Wl,--gc-sections' --pkg-config=/usr/bin/pkg-config --pkg-config-flags=--static > ../ffcfg.log 2>&1
make -j4 > ../ffbuild.log 2>&1
