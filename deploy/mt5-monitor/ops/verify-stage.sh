#!/bin/sh
# Check only the named project's containers. Does not change them or read their secrets.
set -eu
unset DOCKER_CONTEXT DOCKER_TLS_VERIFY DOCKER_CERT_PATH
local_docker() { docker --host unix:///var/run/docker.sock "$@"; }
stop() { echo "$1" >&2; exit 1; }
case ${1:-} in
  monitor) limits='250000000 268435456 64' ;;
  desktop) limits='800000000 2147483648 256' ;;
  *) stop 'Choose monitor or desktop.' ;;
esac
kind=$1
id=$(local_docker ps -q --filter "label=org.goldlogic.demo.$kind=1")
case "$id" in ''|*[!0-9a-f]*) stop 'Expected exactly one running instance of this service.' ;; esac
get() { local_docker inspect --type container --format "$1" "$id"; }
[ "$(get '{{.HostConfig.NanoCpus}} {{.HostConfig.Memory}} {{.HostConfig.PidsLimit}}')" = "$limits" ] ||
    stop 'Runtime limits differ from the pilot settings. Investigate before continuing.'
[ "$(get '{{.HostConfig.Privileged}} {{.HostConfig.ReadonlyRootfs}} {{len .HostConfig.PortBindings}}')" = 'false true 0' ] ||
    stop 'Check privilege, write access and host port publishing.'
[ "$(get '{{.HostConfig.NetworkMode}}')" != host ] || stop 'Host networking is prohibited for this pilot.'
[ "$(get '{{.State.Health.Status}}')" = healthy ] || stop 'Service health check has not passed.'
if [ "$kind" = desktop ]; then
    [ "$(get '{{index .Config.Labels "traefik.enable"}}')" = false ] || stop 'Check proxy routing.'
    [ "$(get '{{len .NetworkSettings.Networks}}')" = 1 ] || stop 'The desktop must have one dedicated network.'
    net=$(get '{{range .NetworkSettings.Networks}}{{.NetworkID}}{{end}}')
    [ "$(local_docker network inspect --format '{{.Driver}} {{len .Containers}}' "$net")" = 'bridge 1' ] ||
        stop 'Expected a private bridge with one attached container.'
    address=$(get '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')
    case "$address" in *[!0-9.]*|'') stop 'No desktop IPv4 address available.' ;; esac
    printf 'Private desktop IP (keep local): %s\n' "$address"
fi
echo "$kind passed container checks. Verify broker data separately."
