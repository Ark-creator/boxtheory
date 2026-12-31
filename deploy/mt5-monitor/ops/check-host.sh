#!/bin/sh
# Run with sh on the Linux host. Only report aggregate values, never names or paths.
(
    export LC_ALL=C
    awk -F= '
        $1=="ID" {gsub(/"/,"",$2); if ($2 ~ /^(ubuntu|debian|fedora|alpine|linuxmint|rocky|almalinux|centos|rhel|arch|opensuse-leap)$/) os=$2}
        $1=="VERSION_ID" {gsub(/"/,"",$2); if ($2 ~ /^[0-9]+([.][0-9]+)?([.][0-9]+)?$/) v=$2}
        END {printf "OS: %s %s\n", os ? os : "other Linux", v ? v : "unknown version"}
    ' /etc/os-release || echo 'OS: unavailable'
    arch=$(uname -m)
    case "$arch" in x86_64|aarch64|armv7l|i686|riscv64|ppc64le|s390x) ;; *) arch=other ;; esac
    printf 'Architecture: %s\n' "$arch"
    awk '/^cpu[0-9]+ / {n++} END {if (n) print "Online CPUs:", n}' /proc/stat
    awk '
        /^MemTotal:/ {m=$2} /^MemAvailable:/ {a=$2}
        /^SwapTotal:/ {s=$2} /^SwapFree:/ {f=$2}
        END {
            if (m>0 && a!="") printf "RAM available / total: %.0f / %.0f MiB\n", a/1024,m/1024
            if (s!="" && f!="") printf "Swap used / total: %.0f / %.0f MiB\n", (s-f)/1024,s/1024
        }
    ' /proc/meminfo

    # CPU values are increments since the first sample, excluding guest duplicates.
    before=$(awk '/^cpu / {print;exit}' /proc/stat)
    sleep 3
    awk -v before="$before" '
        /^cpu / && split(before,b)>=9 {
            for (i=2;i<=9;i++) {d[i]=$i-b[i]; total+=d[i]}
            if (total>0) printf "CPU over 3s: %.1f%% busy, %.1f%% I/O wait, %.1f%% steal\n",
                100*(d[2]+d[3]+d[4]+d[7]+d[8])/total,100*d[6]/total,100*d[9]/total
            exit
        }
    ' /proc/stat

    disk() {
        df -Pk "$2" | awk -v label="$1" '
            NR==2 && $2 ~ /^[0-9]+$/ && $4 ~ /^[0-9]+$/ {
                printf "%s available / total: %.1f / %.1f GiB\n",label,$4/1048576,$2/1048576
                ok=1
            }
            END {if (!ok) print label ": unavailable"}
        '
    }
    disk 'Root disk' /
    # Never contact a remote Docker context, even if one is selected in the shell.
    unset DOCKER_CONTEXT DOCKER_TLS_VERIFY DOCKER_CERT_PATH
    export DOCKER_HOST=unix:///var/run/docker.sock
    local_docker() { timeout 8 docker --host "$DOCKER_HOST" "$@"; }
    version=$(local_docker compose version --short) || version=
    printf '%s\n' "$version" | awk '
        NR==1 && /^v?[0-9]+[.][0-9]+[.][0-9]+$/ {v=$0}
        END {print "Docker Compose:", v ? v : "unavailable"}
    '
    info=$(local_docker info --format '{{.ContainersRunning}}:{{.Containers}}:{{.DockerRootDir}}') || info=
    printf '%s\n' "$info" | awk -F: '
        NR==1 && $1 ~ /^[0-9]+$/ && $2 ~ /^[0-9]+$/ {print "Containers running / total:",$1,"/",$2; ok=1}
        END {if (!ok) print "Local Docker status: unavailable"}
    '
    path=${info#*:*:}
    case "$path" in /*) disk 'Docker data disk' "$path" ;; esac
) 2>/dev/null
