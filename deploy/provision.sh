#!/usr/bin/env bash
# Prepara un Ubuntu 24.04 limpio: swap, cortafuegos, Docker y un usuario de despliegue. Seguro de repetir.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Corre como root"; exit 1; }
export DEBIAN_FRONTEND=noninteractive

# Swap de 4 GB (el servidor tiene poca memoria y la compilacion de la web la necesita)
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  grep -q '/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
  sysctl -w vm.swappiness=20 >/dev/null; echo 'vm.swappiness=20' > /etc/sysctl.d/99-swap.conf
fi

apt-get update -y && apt-get upgrade -y
apt-get install -y ca-certificates curl git ufw fail2ban unattended-upgrades postgresql-client

# Docker (repositorio oficial)
if ! command -v docker >/dev/null; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release; echo $VERSION_CODENAME) stable" > /etc/apt/sources.list.d/docker.list
  apt-get update -y && apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
# Limita el tamano de los registros de Docker
mkdir -p /etc/docker && echo '{"log-driver":"json-file","log-opts":{"max-size":"20m","max-file":"3"}}' > /etc/docker/daemon.json
systemctl enable --now docker && systemctl restart docker

# Cortafuegos: solo SSH. La web entra por el tunel de Cloudflare (no hay puertos abiertos).
ufw default deny incoming && ufw default allow outgoing && ufw allow 22/tcp && ufw --force enable
systemctl enable --now fail2ban

# Usuario de despliegue (sin contrasena; entra con las mismas llaves autorizadas de root)
id deploy >/dev/null 2>&1 || adduser --disabled-password --gecos "" deploy
usermod -aG docker deploy
mkdir -p /home/deploy/.ssh && cp /root/.ssh/authorized_keys /home/deploy/.ssh/authorized_keys
chown -R deploy:deploy /home/deploy/.ssh && chmod 700 /home/deploy/.ssh && chmod 600 /home/deploy/.ssh/authorized_keys

# Carpeta de variables (solo la lee root y el grupo deploy)
mkdir -p /etc/nidoguard && chown root:deploy /etc/nidoguard && chmod 750 /etc/nidoguard
mkdir -p /srv/nidoguard /var/backups/nidoguard && chown deploy:deploy /srv/nidoguard /var/backups/nidoguard
echo "Servidor listo."
