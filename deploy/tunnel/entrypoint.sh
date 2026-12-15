#!/bin/sh
# TUNNEL_PUBKEY = the Mac's public key (one line). Host key is kept in the /keys volume.
set -eu
[ -n "${TUNNEL_PUBKEY:-}" ] || { echo "set TUNNEL_PUBKEY"; exit 1; }
mkdir -p /keys /home/tunnel/.ssh
[ -f /keys/ssh_host_ed25519_key ] || ssh-keygen -q -t ed25519 -N "" -f /keys/ssh_host_ed25519_key
printf '%s\n' "$TUNNEL_PUBKEY" > /home/tunnel/.ssh/authorized_keys
chown -R tunnel:tunnel /home/tunnel/.ssh && chmod 700 /home/tunnel/.ssh && chmod 600 /home/tunnel/.ssh/authorized_keys
exec /usr/sbin/sshd -D -e -f /etc/ssh/sshd_config
