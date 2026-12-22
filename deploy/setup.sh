#!/usr/bin/env bash
# First installation on the Droplet (Ubuntu 24.04, nginx and certbot already present).
# Run as root. Safe to run again: existing secrets, data and nginx sites are kept.
set -euo pipefail
cd "$(dirname "$0")"

API_DOMAIN="${API_DOMAIN:-quiz-api.hasanberatozturk.com}"
WEB_DOMAIN="${WEB_DOMAIN:-quiz.hasanberatozturk.com}"
SITE=/etc/nginx/sites-available/rapidquiz-api

step() { printf '\n== %s\n' "$*"; }
fail() { echo "HATA: $*" >&2; exit 1; }

[ "$(id -u)" = 0 ] || fail "root olarak çalıştır."
nginx -t 2> /dev/null || fail "Mevcut nginx ayarı zaten hatalı; hiçbir şey değiştirilmedi."
getent ahostsv4 "$API_DOMAIN" > /dev/null || fail "$API_DOMAIN için DNS kaydı yok (A kaydı ekle, birkaç dakika bekle)."

step "Takas alanı"
if [ -z "$(swapon --show)" ]; then
  [ -f /swapfile ] || { fallocate -l 2G /swapfile; chmod 600 /swapfile; mkswap /swapfile; }
  swapon /swapfile
  grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
free -m

step "Docker"
if ! docker compose version > /dev/null 2>&1; then
  # "l": only list services that want a restart, so the portfolio is not touched.
  export DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=l
  apt-get update -q
  apt-get install -yq docker.io docker-compose-v2
fi

step "Gizli değerler"
if [ ! -f .env ]; then
  umask 077
  cat > .env <<ENV
API_DOMAIN=$API_DOMAIN
WEB_DOMAIN=$WEB_DOMAIN
DB_PASSWORD=$(openssl rand -hex 24)
DJANGO_SECRET_KEY=$(openssl rand -hex 40)
DJANGO_ADMIN_URL=yonetim-$(openssl rand -hex 6)/
SECURE_HSTS_SECONDS=3600
ENV
  umask 022
fi

step "Uygulama"
bash ./update.sh

step "Zamanlanmış işler"
cat > /etc/cron.d/rapidquiz <<CRON
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
*/15 * * * * root cd $PWD && docker compose exec -T api python manage.py expire_games 2>&1 | logger -t rapidquiz
30 3 * * * root bash $PWD/backup.sh 2>&1 | logger -t rapidquiz
CRON

step "nginx ve HTTPS"
if [ ! -f "$SITE" ]; then
  sed "s/__API_DOMAIN__/$API_DOMAIN/" nginx.conf > "$SITE"
  ln -s "$SITE" /etc/nginx/sites-enabled/rapidquiz-api
  if ! nginx -t; then
    rm -f /etc/nginx/sites-enabled/rapidquiz-api "$SITE"
    fail "nginx ayarı geçersiz; eklenen site geri alındı."
  fi
  systemctl reload nginx
fi
certbot --nginx --non-interactive --redirect --keep-until-expiring -d "$API_DOMAIN"

step "Bitti"
curl -fsS "https://$API_DOMAIN/api/v1/health/" && echo
free -m
echo "Yönetim adresi (paylaşma): https://$API_DOMAIN/$(grep '^DJANGO_ADMIN_URL=' .env | cut -d= -f2)"
