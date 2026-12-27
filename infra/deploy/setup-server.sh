#!/usr/bin/env bash
# Prepares a fresh Ubuntu 24.04 server for BodyScript. Run once as root, from your own computer:
#
#   scp infra/deploy/setup-server.sh ~/.ssh/id_ed25519.pub ~/.ssh/bodyscript-deploy.pub root@SERVER_IP:/root/
#   ssh root@SERVER_IP bash /root/setup-server.sh /root/id_ed25519.pub /root/bodyscript-deploy.pub
#
# What it does: a "deploy" user that signs in with those keys only, no root or password SSH, Docker with log limits,
# a firewall that allows SSH, HTTP and HTTPS only, automatic security updates, 2 GB of swap and /opt/bodyscript.
# Safe to run again. Keep your root session open until `ssh deploy@SERVER_IP` works in a second terminal.
set -euo pipefail

say() { printf '\n==> %s\n' "$*"; }
fail() { printf 'error: %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || fail "run this as root"
[ $# -ge 1 ] || fail "usage: setup-server.sh PUBLIC_KEY_FILE..."
# shellcheck source=/dev/null
. /etc/os-release
[ "${ID:-}" = ubuntu ] || fail "this script is for Ubuntu, not ${ID:-an unknown system}"
for key in "$@"; do
  ssh-keygen -l -f "$key" >/dev/null 2>&1 || fail "$key is not a public key"
  ! grep -q 'PRIVATE KEY' "$key" || fail "$key is a private key; copy the .pub file instead"
done

export DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a
apt_get() { apt-get -o DPkg::Lock::Timeout=300 -o Dpkg::Options::=--force-confold -y "$@"; }

say "Updating the system"
apt_get update
apt_get upgrade
apt_get install ca-certificates curl gnupg ufw fail2ban unattended-upgrades rsync openssh-server sudo

say "Creating the deploy user"
id deploy >/dev/null 2>&1 || useradd --create-home --shell /bin/bash deploy
passwd --lock deploy >/dev/null
echo 'deploy ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/90-bodyscript
chmod 440 /etc/sudoers.d/90-bodyscript
visudo -cf /etc/sudoers.d/90-bodyscript >/dev/null
install -d -m 700 -o deploy -g deploy /home/deploy/.ssh
touch /home/deploy/.ssh/authorized_keys
for key in "$@"; do
  line=$(head -n 1 "$key")
  grep -qxF "$line" /home/deploy/.ssh/authorized_keys || echo "$line" >> /home/deploy/.ssh/authorized_keys
done
chown deploy:deploy /home/deploy/.ssh/authorized_keys
chmod 600 /home/deploy/.ssh/authorized_keys

say "Installing Docker"
mkdir -p /etc/docker
echo '{ "log-driver": "json-file", "log-opts": { "max-size": "10m", "max-file": "3" } }' > /etc/docker/daemon.json
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $VERSION_CODENAME stable" \
  > /etc/apt/sources.list.d/docker.list
apt_get update
apt_get install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
usermod -aG docker deploy
systemctl enable --now docker

if [ -z "$(swapon --show --noheadings)" ]; then
  say "Adding 2 GB of swap" # absorbs short memory peaks while several photos are read at once
  if fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile; then
    grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
  else
    rm -f /swapfile
    echo "warning: could not add swap on this disk; carrying on without it"
  fi
fi

say "Turning on automatic security updates"
printf 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n' \
  > /etc/apt/apt.conf.d/20auto-upgrades

say "Turning on the firewall (SSH, HTTP and HTTPS only)"
ufw default deny incoming
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable
systemctl enable --now fail2ban

install -d -o deploy -g deploy /opt/bodyscript /opt/bodyscript/backups /opt/bodyscript/infra

say "Limiting SSH to keys, without root"
# 00- sorts first, and sshd keeps the first value it reads: it wins over the provider's own files in this folder
printf 'PermitRootLogin no\nPasswordAuthentication no\nKbdInteractiveAuthentication no\n' \
  > /etc/ssh/sshd_config.d/00-bodyscript.conf
mkdir -p /run/sshd
sshd -t
settings=$(sshd -T)
for want in 'permitrootlogin no' 'passwordauthentication no' 'pubkeyauthentication yes'; do
  grep -qx "$want" <<<"$settings" || fail "sshd does not have '$want'; look for it in /etc/ssh/sshd_config"
done
systemctl restart ssh

say "Done. Keep this session open and check 'ssh deploy@SERVER_IP' from a second terminal."
if [ -f /var/run/reboot-required ]; then
  echo "A system update needs a restart: once that works, run 'sudo reboot' as deploy."
fi
