#!/bin/sh
# A senha do usuário do laboratório vem da variável de ambiente (nada hardcoded).
set -e
echo "${LAB_USER:-admin}:${LAB_PASS:?defina LAB_PASS}" | chpasswd
exec /usr/sbin/sshd -D -e
