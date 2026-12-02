#!/bin/sh
set -eu
cd "$(dirname "$0")"
lab_id=$(docker run -d --rm -e MYSQL_ALLOW_EMPTY_PASSWORD=yes mysql:8.4)
trap 'docker stop "$lab_id" >/dev/null 2>&1 || true' EXIT
tries=0
# TCP chỉ bên trong container. Init server tạm của entrypoint không nhận TCP.
until docker exec "$lab_id" mysql --protocol=tcp -h127.0.0.1 -uroot -Nse 'SELECT 1' >/dev/null 2>&1; do
  tries=$((tries+1))
  if [ "$tries" -ge 100 ]; then docker logs --tail 12 "$lab_id"; exit 1; fi
  sleep 2
done
docker exec -i "$lab_id" mysql --table -uroot < mysql84.sql
