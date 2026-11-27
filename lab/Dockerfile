# "Roteador" de laboratório: um Linux com SSH e um arquivo /etc/router.conf
FROM debian:12-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends openssh-server \
 && rm -rf /var/lib/apt/lists/* \
 && mkdir -p /run/sshd \
 && useradd -m -s /bin/bash admin
COPY router.conf /etc/router.conf
COPY entrypoint.sh /entrypoint.sh
RUN chmod 644 /etc/router.conf && chmod +x /entrypoint.sh
EXPOSE 22
ENTRYPOINT ["/entrypoint.sh"]
