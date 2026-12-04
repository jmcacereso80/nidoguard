#!/usr/bin/env bash
# Respaldo diario de la base gestionada a R2 (formato comprimido de pg_dump). Se programa con cron como usuario deploy.
# Requiere en /etc/nidoguard/.env: DATABASE_URL (sin el prefijo +psycopg lo arma este script), R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY y R2_BACKUP_BUCKET.
set -euo pipefail
# Lee solo las variables que necesita, sin "source": un valor con espacios en el .env rompia el respaldo (desde el 2 de dic no corria).
for n in DATABASE_URL R2_ACCESS_KEY_ID R2_SECRET_ACCESS_KEY R2_BACKUP_BUCKET CLOUDFLARE_ACCOUNT_ID; do
  v=$(grep -E "^$n=" /etc/nidoguard/.env | tail -1 | cut -d= -f2- | sed -e 's/^"//' -e 's/"$//' -e "s/^'//" -e "s/'$//")
  export "$n=$v"
done
URL="${DATABASE_URL/postgresql+psycopg:/postgresql:}"
F="/var/backups/nidoguard/nidoguard-$(date -u +%Y%m%d-%H%M).dump"
docker run --rm -e URL="$URL" postgres:18 sh -c 'pg_dump --no-owner --no-privileges -Fc "$URL"' > "$F"
[ -s "$F" ] || { echo "respaldo vacio"; exit 1; }
docker run --rm -v /var/backups/nidoguard:/b -e AWS_ACCESS_KEY_ID="$R2_ACCESS_KEY_ID" -e AWS_SECRET_ACCESS_KEY="$R2_SECRET_ACCESS_KEY" -e AWS_DEFAULT_REGION=auto amazon/aws-cli \
  --endpoint-url "https://${CLOUDFLARE_ACCOUNT_ID}.r2.cloudflarestorage.com" s3 cp "/b/$(basename "$F")" "s3://${R2_BACKUP_BUCKET}/diario/$(basename "$F")" --only-show-errors
# Conserva 7 dias en disco; en R2 la retencion se define con una regla del bucket
find /var/backups/nidoguard -name '*.dump' -mtime +7 -delete
echo "Respaldo listo: $(basename "$F") ($(du -h "$F" | cut -f1))"
