# Dağıtım rehberi (DigitalOcean App Platform)

İki ayrı uygulama kurulur: önce API (`rapidquiz-backend`), sonra web (`rapidquiz-frontend`).
Tanımlar iki repodaki `.do/app.yaml` dosyalarındadır ve `main` dalını yayınlar.

## 1. Hazırlık

- DigitalOcean hesabı ve GitHub hesabının App Platform'a bağlanması (iki repoya erişim).
- Alan adı. Dosyalardaki `rapidquiz.app` ve `api.rapidquiz.app` örnektir; her iki `app.yaml`
  içinde kendi adınla değiştir. Aşağıdaki değerler birbirini tutmalıdır:

| Değer | Nerede | Örnek |
| --- | --- | --- |
| `ALLOWED_HOSTS` | API | `api.rapidquiz.app` |
| `CSRF_TRUSTED_ORIGINS` | API | `https://api.rapidquiz.app` |
| `CORS_ALLOWED_ORIGINS` | API | `https://rapidquiz.app` (sonunda `/` yok) |
| `VITE_API_URL` | Web | `https://api.rapidquiz.app/api/v1` |

- Gizli değerler. Repoya yazılmaz, yalnızca panelde girilir:
  - `DJANGO_SECRET_KEY`: `python -c "import secrets; print(secrets.token_urlsafe(60))"`
  - `DJANGO_ADMIN_URL`: tahmin edilmesi zor bir yol, sonunda `/` ile.

## 2. Veritabanı

`app.yaml` bir geliştirme veritabanı açar (`production: false`); deneme için yeterlidir.
Gerçek yayın için yönetilen bir PostgreSQL 18 cluster'ı aç, sonra `production: true` ve
`cluster_name` ver. Günlük yedek yalnızca yönetilen cluster'da vardır.

## 3. API

1. `.do/app.yaml` tanımıyla uygulamayı oluştur, gizli değerleri panelde gir.
2. Dağıtımdan önce `migrate` işi çalışır: tabloları kurar ve 200 soruyu yükler.
   İlk dağıtım geliştirme veritabanında `permission denied for schema public` ile durursa
   yeniden dağıt; platform bu izni dağıtım sırasında verir.
3. Alan adını ekle, sertifikanın çıkmasını bekle.
4. Konsolda yönetici hesabını aç: `python manage.py createsuperuser`

## 4. Web

`.do/app.yaml` tanımıyla uygulamayı oluştur ve alan adını ekle. `VITE_API_URL` derlenen
dosyaya yazılır; değişirse yeniden dağıtmak gerekir.

## 5. Yayın sonrası kontrol

- [ ] `https://<api>/api/v1/health/` 200 dönüyor, yönlendirme döngüsü yok.
- [ ] Web'de bir oyun baştan sona oynanıyor, skor tabloya düşüyor (CORS çalışıyor).
- [ ] Soru sayfası yenilenince 404 gelmiyor.
- [ ] Admin girişi çalışıyor, CSS yükleniyor.
- [ ] Hız sınırı istemciyi ayırıyor: bir ağdan 1 dakikada 20'den fazla `POST /games/` 429
      almalı, aynı anda başka bir ağdan (ör. mobil veri) oyun başlatılabilmeli. API istemciyi
      `DO-Connecting-IP` başlığından tanır (`CLIENT_IP_HEADER`).
- [ ] `expire-games` işi 15 dakikada bir başarıyla çalışıyor.
- [ ] Yönetilen cluster'da bir yedek geri yüklenerek denendi.
- [ ] CPU, bellek ve hata uyarıları ile `/api/v1/health/` için dış uptime kontrolü tanımlı.
- [ ] HTTPS sorunsuzsa `SECURE_HSTS_SECONDS` satırı silindi (varsayılan 1 yıl).

## Geri alma

App Platform'da önceki dağıtıma "Rollback" ile dönülür. Migrasyonlar geri alınmaz; tablo
silen ya da değiştiren bir migrasyonu iki ayrı dağıtıma böl.
