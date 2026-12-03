#!/usr/bin/env bash
# First-boot setup for the Task Factory VM (Ubuntu 24.04). Idempotent: safe to run on every boot.
set -euo pipefail
MARKER=/var/lib/taskfactory-setup-done
if [ -f "$MARKER" ]; then echo "TASKFACTORY_SETUP: already done"; exit 0; fi

export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y --no-install-recommends docker.io docker-compose-v2 docker-buildx git python3 python3-venv python3-pip make curl ca-certificates
systemctl enable --now docker

# let every human login user run docker without sudo (users created later by `gcloud compute ssh` get it
# via /etc/skel-style hook below)
groupadd -f docker
for u in $(awk -F: '$3 >= 1000 && $3 < 65534 {print $1}' /etc/passwd); do usermod -aG docker "$u" || true; done
cat >/etc/profile.d/taskfactory-docker-group.sh <<'EOF'
# add new interactive users to the docker group on first login (takes effect on the next login)
if ! id -nG | grep -qw docker; then sudo usermod -aG docker "$USER" 2>/dev/null || true; fi
EOF

docker run --rm hello-world >/dev/null && echo "TASKFACTORY_SETUP: docker ok $(docker --version)"
touch "$MARKER"
echo "TASKFACTORY_SETUP: done"
