#!/bin/bash
cd /tmp/k1-up/nginx-1.30.9
make clean >/dev/null
./configure --crossbuild=Linux::mipsel --with-cc=/tmp/k1-up/cc --with-cc-opt='-Os -D_LARGEFILE_SOURCE -D_LARGEFILE64_SOURCE -D_FILE_OFFSET_BITS=64 -Wno-error' --prefix=/usr --conf-path=/etc/nginx/nginx.conf --sbin-path=/usr/sbin/nginx --pid-path=/var/run/nginx.pid --lock-path=/var/run/lock/nginx.lock --user=www-data --group=www-data --error-log-path=/var/log/nginx/error.log --http-log-path=/var/log/nginx/access.log --http-client-body-temp-path=/var/tmp/nginx/client-body --http-proxy-temp-path=/var/tmp/nginx/proxy --http-fastcgi-temp-path=/var/tmp/nginx/fastcgi --http-scgi-temp-path=/var/tmp/nginx/scgi --http-uwsgi-temp-path=/var/tmp/nginx/uwsgi --without-select_module --without-poll_module --without-http-cache --without-pcre2 > /tmp/k1-up/cfg.log 2>&1
tail -12 /tmp/k1-up/cfg.log
