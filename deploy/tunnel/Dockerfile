# Stanley tunnel gate: a tiny sshd that accepts ONE reverse tunnel from your Mac.
# The Mac runs `ssh -R 0.0.0.0:7788:127.0.0.1:7789 tunnel@<server> -p 2222` (scripts/tunnel.sh); the server's proxy
# (Traefik/Coolify) sends https://stanley.<domain> to this container's port 7788, i.e. to your Mac.
# Nothing else is allowed: no shell, no local forwarding, only key login for the user "tunnel".
FROM alpine:3.20
RUN apk add --no-cache openssh-server \
    && adduser -D -h /home/tunnel -s /sbin/nologin tunnel \
    && sed -i 's/^tunnel:!/tunnel:*/' /etc/shadow
COPY sshd_config /etc/ssh/sshd_config
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
EXPOSE 2222 7788
HEALTHCHECK --interval=30s --timeout=3s CMD nc -z 127.0.0.1 2222 || exit 1
ENTRYPOINT ["/entrypoint.sh"]
