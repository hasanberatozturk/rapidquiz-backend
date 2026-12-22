# Dağıtım rehberi

| Parça | Yer | Adres |
| --- | --- | --- |
| Web | App Platform, statik site | `https://quiz.hasanberatozturk.com` |
| API ve PostgreSQL | Mevcut Droplet, Docker (`deploy/`) | `https://quiz-api.hasanberatozturk.com` |

API, Droplet'te portfolyo sitesiyle aynı nginx'in arkasında, 127.0.0.1:8001'de çalışır.
(`.do/app.yaml`, API'yi ileride App Platform'a taşımak için duruyor.)

## 1. DNS

DigitalOcean'da Networking > Domains > `hasanberatozturk.com`: `quiz-api` için Droplet'i
gösteren bir A kaydı ekle. `quiz` kaydını web uygulamasına alan adı eklerken platform oluşturur.

## 2. API (Droplet konsolunda, root)

```bash
git clone https://github.com/hasanberatozturk/rapidquiz-backend.git /opt/rapidquiz-backend
bash /opt/rapidquiz-backend/deploy/setup.sh
```

Betik 2 GB takas alanı açar, Docker'ı kurar, gizli değerleri `deploy/.env` içinde üretir,
tabloları ve 200 soruyu yükler, nginx'e yeni bir site ekler ve sertifika alır. Portfolyonun
dosyalarını ve nginx ayarını değiştirmez. Yarıda kalırsa yeniden çalıştırılabilir.

Yönetici hesabı:

```bash
cd /opt/rapidquiz-backend/deploy && docker compose exec api python manage.py createsuperuser
```

## 3. Web

`rapidquiz-frontend` reposunu App Platform'da statik site olarak ekle (`.do/app.yaml`).

## 4. Kontrol

- [ ] `https://quiz-api.hasanberatozturk.com/api/v1/health/` 200 dönüyor.
- [ ] Portfolyo sitesi hâlâ açılıyor.
- [ ] Web'de bir oyun baştan sona oynanıyor, skor tabloya düşüyor.
- [ ] Soru sayfası yenilenince 404 gelmiyor.
- [ ] Admin girişi çalışıyor, CSS yükleniyor.
- [ ] Bir hafta sorunsuz geçince `deploy/.env` içinde `SECURE_HSTS_SECONDS=31536000` yapıldı.

## Yeni sürüm yayınlama

```bash
cd /opt/rapidquiz-backend && git pull --ff-only && bash deploy/update.sh
```

Web, `main` dalına her birleştirmede kendiliğinden yayınlanır.

## Yedek ve geri yükleme

Her gece 03:30'da `/var/backups/rapidquiz` altına yedek alınır, 14 gün saklanır. Yedekler aynı
sunucudadır: Droplet kaybolursa onlar da gider. Ara sıra bilgisayarına kopyala ya da Droplet
yedeklerini (ücretli) aç.

Geri yükleme mevcut veriyi yedektekiyle değiştirir:

```bash
cd /opt/rapidquiz-backend/deploy
docker compose stop api
docker compose exec -T db pg_restore -U rapidquiz -d rapidquiz --clean --if-exists < /var/backups/rapidquiz/DOSYA.dump
docker compose start api
```

## Sorun giderme

```bash
cd /opt/rapidquiz-backend/deploy
docker compose ps
docker compose logs --tail 100 api
grep rapidquiz /var/log/syslog | tail
```
