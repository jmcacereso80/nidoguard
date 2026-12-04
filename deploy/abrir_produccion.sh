#!/usr/bin/env bash
# Abre NidoGuard a produccion real. Correr UNA vez como root en el servidor:  sudo /srv/nidoguard/deploy/abrir_produccion.sh
# - Busqueda de tecnicos real (Google Maps via Apify), sin tecnicos inventados.
# - Quita las listas de numeros/correos permitidos (vacio = todos).
# - Enciende el horario de llamadas (L-V 9-19, sabado 9-17, domingo 9-14, hora de Mexico).
# Hace respaldo del .env y no imprime ningun valor. Para deshacer: ver la ultima linea que imprime.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Corre con sudo."; exit 1; }
ENVF=/etc/nidoguard/.env
[ -r "$ENVF" ] || { echo "Falta $ENVF"; exit 1; }
RESP="$ENVF.$(date +%Y%m%d-%H%M%S).bak"
cp -p "$ENVF" "$RESP"
poner() {  # poner NOMBRE VALOR: cambia la linea si existe, si no la agrega
  if grep -q "^$1=" "$ENVF"; then sed -i "s|^$1=.*|$1=$2|" "$ENVF"; else echo "$1=$2" >> "$ENVF"; fi
  echo "  $1 actualizado"
}
poner PROVIDER_SOURCE apify
poner CALLS_WINDOW_ENABLED true
poner CALLS_ALLOWLIST ""
poner WHATSAPP_ALLOWLIST ""
poner EMAILS_ALLOWLIST ""
cd /srv/nidoguard
SHA=$(cat .ultima)
echo "Reiniciando con la version $SHA ..."
GIT_SHA=$SHA docker compose --env-file "$ENVF" -f docker-compose.prod.yml up -d --no-build --force-recreate api worker prefect
for i in $(seq 1 30); do
  if GIT_SHA=$SHA docker compose --env-file "$ENVF" -f docker-compose.prod.yml exec -T api python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=4)" >/dev/null 2>&1; then
    echo "Listo: produccion abierta. Respaldo: $RESP"; echo "Para deshacer: sudo cp -p $RESP $ENVF && reinicia con este mismo comando de arriba."; exit 0; fi
  sleep 3
done
echo "La API no respondio. Restaurando el respaldo."; cp -p "$RESP" "$ENVF"
GIT_SHA=$SHA docker compose --env-file "$ENVF" -f docker-compose.prod.yml up -d --no-build --force-recreate api worker prefect; exit 1
