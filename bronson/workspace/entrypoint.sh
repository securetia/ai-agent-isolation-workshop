#!/bin/sh
set -eu

# Sembrar un sitio Hugo mínimo si el volumen está vacío o sólo tiene
# artefactos generados por un Hugo anterior (sin config ni content).
mkdir -p /home/user/workspace
if [ ! -f /home/user/workspace/hugo.toml ] \
    && [ ! -f /home/user/workspace/config.toml ] \
    && [ ! -d /home/user/workspace/content ]; then
    rm -f /home/user/workspace/.hugo_build.lock
    cp -R /opt/workspace-sample/. /home/user/workspace/
fi

exec /usr/bin/supervisord -c /etc/supervisor/conf.d/supervisord.conf
