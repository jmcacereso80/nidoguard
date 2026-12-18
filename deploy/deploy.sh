#!/usr/bin/env bash
# Despliega la version actual de la rama. Uso (como usuario deploy): deploy/deploy.sh [rama]
# Compila imagenes con el commit nuevo, aplica migraciones, reinicia y revisa /health. Si falla, vuelve a la version anterior.
set -euo pipefail
cd /srv/nidoguard
RAMA="${1:-main}"
ENVF=/etc/nidoguard/.env
[ -r "$ENVF" ] || { echo "Falta $ENVF"; exit 1; }
PREV=$(cat .ultima 2>/dev/null || echo "")
git fetch -q origin "$RAMA" && git checkout -q "$RAMA" && git reset -q --hard "origin/$RAMA"
export GIT_SHA=$(git rev-parse --short HEAD)
DC="docker compose --env-file $ENVF -f docker-compose.prod.yml"
echo "== Compilando $GIT_SHA =="
$DC build
echo "== Migraciones =="
$DC run --rm --no-deps api alembic upgrade head
echo "== Reiniciando =="
$DC up -d --remove-orphans
for i in $(seq 1 30); do
  if $DC exec -T api python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=4)" >/dev/null 2>&1; then OK=1; break; fi; sleep 3
done
if [ "${OK:-0}" != 1 ]; then
  echo "La API no respondio. Volviendo a ${PREV:-ninguna}"; $DC logs --tail=40 api || true
  [ -n "$PREV" ] && GIT_SHA=$PREV $DC up -d --no-build || true
  exit 1
fi
echo "$GIT_SHA" > .ultima
# El disco se llenaba con imagenes viejas (una por deploy): se borran las que ya no usa nadie y tienen mas de un dia
docker image prune -af --filter "until=24h" >/dev/null
docker builder prune -af --filter "until=48h" >/dev/null
echo "Listo: $GIT_SHA"
