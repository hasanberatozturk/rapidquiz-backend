# Rapid Quiz – Proje Dokümanı

Dec 15, 2026 @Hasan Berat

## 1. Proje özeti ve kapsam

Rapid Quiz, yazılım ve bilgisayar alanında 5 kategoride, soru başına 5 saniye süre tanıyan hızlı tempolu bir bilgi yarışmasıdır. Kayıt ve giriş yoktur; oyuncu quiz sonunda yalnızca takma adını girer, puanı hesaplanır ve ilk 10 skor tablosu gösterilir.

**Hedefler**

- Web (Vue.js) ve ileride yapılacak mobil uygulamanın aynı REST API'yi kullanması.
- Soruların ve doğru cevapların istemciye hiç sızmadan, sunucuda doğrulanması.
- Gençlere yönelik, canlı ve hızlı hissettiren modern arayüz.

**Kapsam içi**

- 5 kategori × 40 soruluk havuz = 200 soru (çoktan seçmeli); her oyunda havuzdan rastgele 20 soru sorulur.
- Soru başına ayrı ekran, 5 saniyelik geri sayım, geri dönüş ve atlama yok.
- Oyun sonunda takma ad girişi, puan hesabı, kategori bazlı ilk 10 tablosu.
- Frontend ve backend için ayrı repolar; ikisi de DigitalOcean'da yayınlanır (web: static site, API: Docker ile servis).

**Kapsam dışı (ilk sürüm)**

- Kullanıcı kaydı, giriş, profil, şifre yönetimi.
- Çok oyunculu / canlı yarışma modu.
- Soru ekleme arayüzü (sorular Django admin üzerinden yönetilir).
- Mobil uygulamanın kendisi (yalnızca API ve mimari buna hazır olacak; teknoloji kararı sonraya bırakıldı).

**Kararlar**

| Konu | Karar |
| --- | --- |
| Backend | Django + Django REST Framework |
| Frontend | Vue.js 3 (ayrı repo) |
| Veritabanı | PostgreSQL |
| Dil | Türkçe (arayüz ve sorular) |
| Puanlama | Doğru cevap + hız bonusu |
| Mobil teknoloji | Sonra netleştirilecek |

## 2. Kategoriler ve soru içeriği

Beş kategori vardır; her kategoride 40 soruluk bir havuz bulunur (toplam 200 soru). Her oyunda bu havuzdan rastgele 20 soru seçilir, böylece oyuncular tekrar oynadığında hep aynı sorularla karşılaşmaz. Kategori listesi veritabanında tutulduğu için sonradan değiştirilebilir.

| # | Kategori | Kapsam örneği |
| --- | --- | --- |
| 1 | Python | Söz dizimi, veri tipleri, standart kütüphane |
| 2 | JavaScript | Dil temelleri, DOM, async, ES6+ |
| 3 | Veritabanı ve SQL | SELECT/JOIN, indeks, normalizasyon, transaction |
| 4 | Ağ ve Güvenlik | HTTP, DNS, TCP/IP, şifreleme, OWASP temelleri |
| 5 | Algoritma ve Veri Yapıları | Karmaşıklık, sıralama, ağaçlar, graflar |

**Soru kuralları**

- Her soru 4 şıklıdır ve tek doğru cevabı vardır.
- Soru metni çok kısa olmalıdır (en fazla 2 satır); 5 saniyede okunup cevaplanabilmelidir.
- Şıkların sırası her oyunda rastgele karıştırılır; soru sırası da kategori içinde rastgeledir.
- Havuzdaki zorluk karması her kategoride yaklaşık 14 kolay, 16 orta, 10 zor olur.
- Her oyunda 20 soru havuzdan rastgele seçilir; zorluk dağılımı oyun başına yaklaşık 7 kolay, 8 orta, 5 zor tutulur.
- Tekrarı azaltmak için istemci son oynadığı oyunun soru kimliklerini `exclude_question_ids` olarak gönderir; sunucu önce bu soruların dışındakilerden seçer. 40 soruluk havuzda 20 soru dışlanınca ardışık iki oyunda aynı soru çıkmaz. Hesap olmadığı için bu liste yalnızca cihazda tutulur.
- Kod içeren sorularda en fazla 1–2 satırlık kod parçası kullanılır.
- Sorular ilk sürümde seed (JSON/fixture) dosyasıyla yüklenir; sonrasında Django admin ile yönetilir.
- Her kategori tam 40 aktif soru içermelidir; bunu bir yönetim komutu (`check_questions`) denetler.

## 3. Kullanıcı akışı ve ekranlar

Oyuncu bir kategori seçer, 20 soruyu sırayla ve geri dönmeden cevaplar, sonunda ismini girip skor tablosunu görür.

1. **Ana sayfa:** Uygulama adı, kısa açıklama ve 5 kategori kartı. Oyuncu bir kart seçer.
2. **Hazır ol:** Kategori adı, kuralların tek satırlık özeti ve "Başla" düğmesi. Başla'ya basıldığında 3-2-1 geri sayımı gösterilir.
3. **Soru ekranı (×20):** Her soru ayrı bir ekran ve ayrı bir adrestir. Üstte ilerleme (örn. 7/20) ve 5 saniyelik süre çubuğu, ortada soru, altta 4 şık bulunur.
   - Oyuncu şıkkı seçince cevap kilitlenir, kısa bir doğru/yanlış geri bildirimi (yaklaşık 0,8 sn) gösterilir ve sonraki soruya geçilir.
   - Süre dolarsa cevap boş sayılır ve otomatik olarak sonraki soruya geçilir.
   - Geri butonu, soruyu atlama ve ileri adrese elle gitme engellenir.
4. **Sonuç ekranı:** Toplam puan, doğru sayısı ve ortalama cevap süresi. Oyuncu takma adını girer (2–15 karakter) ve "Kaydet" der.
5. **Skor tablosu:** Seçilen kategorinin ilk 10'u, oyuncunun sırası vurgulanmış olarak gösterilir. "Tekrar oyna" ve "Başka kategori" butonları bulunur.

**Kural kararları**

- Skor tablosu kategori bazlıdır (her kategoriye ayrı ilk 10). Ana sayfada kategori sekmeleriyle de açılabilir.
- Sayfa yenilenirse oyun sunucuda kaldığı yerden devam eder; süre sunucu saatine göre akışını sürdürür, yani yenilemek ek süre kazandırmaz.
- Quiz yarım bırakılırsa skor kaydedilmez; oyun 30 dakika sonra geçersiz sayılır.
- Aynı takma ad birden fazla kez kullanılabilir (hesap yoktur).

## 4. Oyun kuralları ve puanlama

Doğru cevap 100 puan, kalan süreye göre en fazla 50 bonus puan kazandırır; yanlış veya boş cevap 0 puandır. Bir oyunun alabileceği en yüksek puan 20 × 150 = 3000'dir.

```latex
soru\_puanı = \begin{cases} 100 + \operatorname{round}\left(50 \cdot \dfrac{5000 - t}{5000}\right) & \text{cevap doğru ise} \\ 0 & \text{yanlış veya süre doldu ise} \end{cases}
```

Burada t, sorunun sunucudan gönderildiği an ile cevabın sunucuya ulaştığı an arasındaki süredir (milisaniye, 0–5000 arasına sınırlanır).

| Kural | Değer |
| --- | --- |
| Soru süresi | 5 saniye (sunucu saatiyle ölçülür) |
| Ağ gecikmesi toleransı | 500 ms; 5,5 sn'den sonra gelen cevap boş sayılır |
| Doğru cevap taban puanı | 100 |
| Hız bonusu | 0–50 (doğrusal) |
| Yanlış / boş cevap | 0 puan, ceza yok |
| Aynı soruya ikinci cevap | Reddedilir (409) |
| Eşitlik bozma | Yüksek puan, eşitse düşük toplam süre, eşitse eski kayıt önde |
| Skor tablosu | Kategori başına ilk 10 |

**Oyun durumları:** `started` → `in_progress` → `finished` → `submitted` (isim girildi, skor tabloya yazıldı). Yarım kalan oyun `expired` olur.

## 5. Sistem mimarisi ve teknoloji yığını

Sistem üç katmandır: istemciler, tek bir REST API ve PostgreSQL. İstemciler yalnızca soru gösterir ve seçilen şıkkı gönderir; süre ve puan kararlarının tamamı API'dedir.

*Diagram: Web ve mobil istemciler aynı API üzerinden konuşur (sistem mimarisi · 2 istemci, 1 API, 1 veritabanı)*

Kesikli çizgiler henüz yapılmamış mobil istemciyi gösterir; API onun için de aynı şekilde hazırdır.

| Katman | Teknoloji | Neden |
| --- | --- | --- |
| API | Django 5.2 LTS + Django REST Framework 3.18 | Hızlı geliştirme, hazır admin paneli, olgun ekosistem |
| API şeması | drf-spectacular (OpenAPI) | Web ve mobil ekibin ortak sözleşmesi |
| Veritabanı | PostgreSQL 18 | İlişkisel veri, kısmi unique indeks, güvenilir transaction |
| Web | Vue 3.5 + Vite 8 + TypeScript | Ayrı repo, hızlı derleme, tip güvenliği |
| Sunucu | gunicorn + WhiteNoise, Docker | Basit ve taşınabilir dağıtım |

**Sürüm politikası (15 Aralık 2026 itibarıyla)**

Kararlılık önceliklidir: Django'da uzun süreli destek (LTS) sürümü, diğer bileşenlerde güncel kararlı sürümler seçildi. Beta ve aday (RC) sürümler kullanılmaz, tüm sürümler kilitlenir.

| Bileşen | Seçilen sürüm | Not |
| --- | --- | --- |
| Python | 3.14 | Kararlı; güvenlik desteği Ekim 2030'a kadar. Django 5.2'de 3.14 desteği 5.2.8 ile geldi, bu yüzden 5.2.8 veya üzeri kullanılır |
| Django | 5.2 LTS | En kararlı seçim: uzatılmış güvenlik desteği Nisan 2028'e kadar sürer, yıl içinde zorunlu sürüm geçişi gerekmez |
| Django REST Framework | 3.18 | Django 5.2, 6.0 ve 6.1'i destekler |
| PostgreSQL | 18 | Güncel kararlı ana sürüm (18.7). 19 henüz RC aşamasında, production'da kullanılmaz |
| Vue | 3.5 | Güncel kararlı çizgi (3.5.46). 3.6 henüz yayınlanmadı |
| Vite | 8 | 8.3 serisi; Node.js 20.19+ veya 22.12+ ister |
| Node.js | Aktif LTS (en az 22.12) | Yalnızca geliştirme ve derleme için gerekir |

- Sürümler `requirements` dosyaları ve `package-lock.json` ile kilitlenir; Docker imajlarında `latest` etiketi kullanılmaz.
- Proje başlarken tüm bağımlılıkların Django 5.2 ve Python 3.14 ile uyumu CI'da denenir (özellikle drf-spectacular, psycopg ve WhiteNoise); uyumsuz bir paket çıkarsa o paket için uyumlu sürüm veya alternatif seçilir.
- Django 5.2 LTS'in uzatılmış desteği Nisan 2028'de biter; bundan önce bir sonraki LTS sürümüne geçiş planlanır (Django 6.2 LTS Nisan 2027'de bekleniyor).
- Patch (yama) sürümleri aylık kontrolle uygulanır: Django, PostgreSQL ve Vue güvenlik düzeltmeleri önceliklidir.

Kaynaklar: [Django indirme sayfası](https://www.djangoproject.com/download/), [Django Python uyumluluğu](https://docs.djangoproject.com/en/6.1/faq/install/), [Django REST Framework (PyPI)](https://pypi.org/project/djangorestframework/), [PostgreSQL](https://www.postgresql.org/), [Python sürümleri](https://endoflife.date/python), [Vue sürümleri](https://endoflife.date/vue), [Vite 8 duyurusu](https://vite.dev/blog/announcing-vite8.html).

## 6. Veritabanı tasarımı (PostgreSQL)

Doğru cevaplar yalnızca sunucuda tutulur. Bir oyun, 20 soruluk bir oturumdur; her cevap ayrı bir satırdır ve skor tablosu `scores` tablosundan okunur.

**category**

| Alan | Tip | Açıklama |
| --- | --- | --- |
| id | smallint PK |  |
| slug | varchar(40) unique | `python`, `javascript`... |
| name | varchar(80) | Görünen ad |
| icon, color | varchar | Kart simgesi ve vurgu rengi |
| is\_active | boolean |  |

**question**

| Alan | Tip | Açıklama |
| --- | --- | --- |
| id | int PK |  |
| category\_id | FK → category |  |
| text | text | Soru metni |
| code\_snippet | text, null | Opsiyonel kısa kod |
| difficulty | smallint | 1 kolay, 2 orta, 3 zor |
| is\_active | boolean |  |

**choice**

| Alan | Tip | Açıklama |
| --- | --- | --- |
| id | int PK |  |
| question\_id | FK → question | Her soruda 4 şık |
| text | varchar(200) |  |
| is\_correct | boolean | Soru başına tam 1 true (constraint ile garanti) |

**game**

| Alan | Tip | Açıklama |
| --- | --- | --- |
| id | uuid PK | Oyun kimliği, istemci bunu taşır |
| category\_id | FK → category |  |
| status | varchar | started, in\_progress, finished, submitted, expired |
| current\_index | smallint | 0–19 |
| total\_score | int | Cevaplarla güncellenir |
| started\_at, finished\_at | timestamptz |  |
| client\_type | varchar | web, ios, android (istatistik) |

**game\_question**

| Alan | Tip | Açıklama |
| --- | --- | --- |
| game\_id | FK → game |  |
| position | smallint | 0–19; (game\_id, position) unique |
| question\_id | FK → question | Oyun başlarken havuzdan 20 soru seçilip sabitlenir |
| served\_at | timestamptz, null | Soru istemciye gönderildiği an |
| answered\_at | timestamptz, null |  |
| choice\_id | FK, null | Boş = süre doldu |
| is\_correct | boolean, null |  |
| elapsed\_ms | int, null |  |
| points | smallint | 0–150 |

**score**

| Alan | Tip | Açıklama |
| --- | --- | --- |
| id | bigint PK |  |
| game\_id | FK → game, unique | Bir oyun en fazla bir kez kaydedilir |
| category\_id | FK → category |  |
| nickname | varchar(15) |  |
| points | int |  |
| correct\_count | smallint |  |
| total\_time\_ms | int | Eşitlik bozmada kullanılır |
| created\_at | timestamptz |  |

**İndeksler ve kurallar**

- `score (category_id, points DESC, total_time_ms ASC, created_at ASC)`: ilk 10 sorgusu bu indeksle tek taramada gelir.
- `choice` üzerinde kısmi unique indeks: `UNIQUE (question_id) WHERE is_correct`.
- `game_question (game_id, position)` unique; aynı oyunda aynı soru iki kez gelmez.
- Nickname temizlenir (boşluk kesilir, küfür listesi ve HTML karıştırma engeli).

## 7. REST API tasarımı (web ve mobil ortak)

Web ve mobil istemci aynı JSON API'yi kullanır. API oturum çerezi veya CSRF'ye bağlı değildir; bir oyun, oyun başlatılırken dönen `play_token` ile yetkilendirilir (`Authorization: Game <play_token>`). Böylece aynı uçlar taraycıdan da mobil uygulamadan da çağrılabilir.

Temel adres `/api/v1/`; sürüm numarası adreste taşınır, böylece mobil uygulamalar eski sürümle çalışmaya devam eder.

| Metot ve yol | Amaç | Önemli alanlar |
| --- | --- | --- |
| GET `/categories/` | Kategori listesi | id, slug, name, icon, color, question\_count |
| POST `/games/` | Oyun başlatır, havuzdan 20 soru seçip sabitler | GİRİŞ: category (slug), client\_type, exclude\_question\_ids (opsiyonel). ÇIKIŞ: game\_id, play\_token, total\_questions, time\_limit\_ms |
| GET `/games/{id}/current/` | Geçerli soruyu verir; süre bu an başlar | position, question (text, code\_snippet, choices\[id,text\]), remaining\_ms. Doğru cevap hiç dönmez |
| POST `/games/{id}/answer/` | Cevabı gönderir | GİRİŞ: position, choice\_id (boş olabilir). ÇIKIŞ: is\_correct, correct\_choice\_id, points, total\_score, finished |
| GET `/games/{id}/result/` | Biten oyunun özeti | total\_score, correct\_count, avg\_time\_ms |
| POST `/games/{id}/submit/` | Takma adı ve skoru kaydeder | GİRİŞ: nickname. ÇIKIŞ: rank, score |
| GET `/categories/{slug}/leaderboard/` | Kategorinin ilk 10'u | rank, nickname, points, correct\_count |
| GET `/health/` | Sağlık kontrolü | status |

**Davranış kuralları**

- Sunucu her an yalnızca sıradaki soruyu verir; ileri veya geri soruya erişim ve atlama mümkün değildir.
- `current` ilk çağrıldığında `served_at` yazılır; tekrar çağrılırsa aynı soru ve kalan süre döner. Süre dolmuşsa sunucu soruyu boş olarak kapatır ve bir sonrakini verir.
- Cevap sunucuda doğrulanır; puan istemciden alınmaz. İstemci yalnızca seçilen `choice_id`'yi yollar.
- Aynı soruya ikinci cevap `409 Conflict`, süresi geçmiş oyun `410 Gone`, sırası yanlış soru `409` döner.
- Hata gövdesi her yerde aynıdır: `{"error": {"code": "time_expired", "message": "..."}}`. Mobil taraf `code` alanına göre çalışır, mesaj Türkçe'dir.
- Skor tablosu 10 sn önbellekte tutulabilir; oyun uçları asla önbelleğe alınmaz.
- API şeması `drf-spectacular` ile OpenAPI olarak üretilir (`/api/schema/`, `/api/docs/`); mobil ekip istemciyi bu şemadan üretebilir.

## 8. Güvenlik ve hile önleme

Hesap olmadığı için tehdit modeli üç şeye dayanır: doğru cevabı önceden öğrenmek, süreyi manipüle etmek ve skor tablosunu spam'lemek. Tüm önlemler sunucu tarafındadır.

| Risk | Önlem |
| --- | --- |
| Doğru cevabın istemciye sızması | API yanıtlarında `is_correct` yoktur; doğru şık yalnızca cevap verildikten sonra döner |
| Süre hilesi (zamanlayıcıyı durdurma) | Süre sunucu saatiyle `served_at` ve `answered_at` farkından hesaplanır; istemci süresi dikkate alınmaz |
| Puanı elle gönderme | Puan hiçbir uçta istemciden alınmaz, sunucu hesaplar |
| Soru atlama, geri dönme | Sunucu yalnızca `current_index` sorusunu verir ve kabul eder |
| Oyun kimliği tahmini | `game_id` UUIDv4, ek olarak rastgele `play_token`; token veritabanında hash olarak saklanır |
| Aynı oyunun tekrar kaydedilmesi | `score.game_id` unique; durum `submitted` olan oyun yeniden kaydedilemez |
| Skor tablosu spam'i | IP başına hız sınırı (DRF throttling: oyun başlatma 20/dk, submit 10/dk); sadece 20 sorusu da cevaplanmış oyun kaydedilebilir |
| İmkansız skorlar | Her cevabın `elapsed_ms` değeri sürekli 100 ms altındaysa oyun şüpheli işaretlenir ve tabloya yazılmaz |
| XSS ve kötü niyetli takma ad | Nickname uzunluğu 2–15, HTML etiketi reddedilir, Vue'da `v-html` kullanılmaz |
| Çapraz kaynak erişimi | CORS yalnızca web istemcisinin alan adına açık; mobil uygulama CORS'a tabi değildir |

**Genel**

- Gizli anahtarlar ve veritabanı parolası `.env` ile verilir, repoya girmez.
- Production'da `DEBUG=False`, HTTPS zorunlu, `ALLOWED_HOSTS` kısıtlı.
- Django admin ayrı bir adreste ve yalnızca yönetici hesabıyla açılır; iki aşamalı doğrulama önerilir.
- Skor tablosunda kişisel veri tutulmaz; IP adresi saklanmaz, yalnızca hız sınırı için geçici olarak bellekte kullanılır.

## 9. Frontend tasarımı (Vue.js)

Frontend, Vue 3 ile tek sayfalık (SPA) uygulama olarak yazılır; tüm ekranlar `/api/v1/` üzerinden sunucuyla konuşur.

**Teknoloji seçimi**

| Amaç | Araç |
| --- | --- |
| Ana çerçeve | Vue 3 (Composition API) + TypeScript |
| Derleme | Vite |
| Yönlendirme | Vue Router 4 |
| Durum yönetimi | Pinia |
| Stil | Tailwind CSS + özel tema değişkenleri (CSS variables) |
| Animasyon | CSS transitions + Vue `<Transition>`; gerekirse Motion One |
| HTTP | Fetch tabanlı hafif bir sarmalayıcı (tipli) |
| Test | Vitest (birim), Playwright (uçtan uca) |
| Kod kalitesi | ESLint, Prettier, vue-tsc |

**Sayfalar ve adresler**

| Adres | Sayfa |
| --- | --- |
| `/` | Ana sayfa, kategori kartları |
| `/play/:category` | Hazır ol ve geri sayım |
| `/game/:gameId/q/:position` | Soru ekranı (her soru ayrı sayfa) |
| `/game/:gameId/result` | Sonuç ve takma ad formu |
| `/leaderboard/:category` | İlk 10 tablosu |

**Kritik davranışlar**

- Yönlendirme koruyucusu (`beforeEach`): adresteki `position`, sunucunun `current_index` değeriyle aynı değilse kullanıcı doğru soruya yönlendirilir. Geri tuşu ve elle adres değiştirme sonuç vermez.
- Geri sayım `requestAnimationFrame` ile çizilir; başlangıç değeri sunucunun `remaining_ms` yanıtından alınır. Süre 0'a inince boş cevap otomatik gönderilir.
- Cevap gönderilirken şıklar kilitlenir (çift tıklamayı önlemek için); cevap yanıtı gelene kadar sonraki soruya geçilmez.
- Aktif oyunun `gameId` ve `play_token` değerleri `sessionStorage`'da tutulur; sayfa yenilense de oyun devam eder.
- Ağ hatasında tek bir yeniden deneme yapılır; süre bitmişse "Bağlantı sorunu" ekranı gösterilir.
- Ekran okuyucu ve klavye desteği: şıklar 1–4 tuşlarıyla seçilebilir, odak göstergesi belirgindir, hareketi azalt tercihi (`prefers-reduced-motion`) dikkate alınır.

**Klasör yapısı (özet)**

```text
rapidquiz-frontend/
  src/
    api/          # tipli API istemcisi
    components/   # CategoryCard, TimerBar, ChoiceButton, Leaderboard
    pages/        # HomePage, ReadyPage, QuestionPage, ResultPage, LeaderboardPage
    router/       # rotalar ve akış koruyucusu
    stores/       # gameStore (Pinia)
    styles/       # tema değişkenleri, tipografi
  tests/
```

## 10. UI/UX tema ve tasarım dili

Tema, koyu zemin üzerinde parlayan neon vurgular kullanan "arcade / gaming" hissi verir; hedef kitle 15–25 yaş arası gençlerdir. Tüm değerler CSS değişkeni olarak tanımlanır, böylece mobil uygulama aynı renk jetonlarını kullanabilir.

**Renk paleti**

| Jeton | Renk | Kullanım |
| --- | --- | --- |
| `--bg` | `#0F0B2E` (derin lacivert-mor) | Sayfa zemini |
| `--surface` | `#1B1646` | Kartlar, şık butonları |
| `--primary` | `#8B5CF6` (elektrik mor) | Ana butonlar, başlıklar |
| `--accent` | `#FF3D81` (sıcak pembe) | Vurgu, ilerleme, rozetler |
| `--cyan` | `#22D3EE` | İkincil vurgu, bağlantılar |
| `--success` | `#A3E635` (limon yeşili) | Doğru cevap |
| `--danger` | `#FF4D4D` | Yanlış cevap, son 2 saniye |
| `--warning` | `#FACC15` | Süre çubuğu orta aşama |
| `--text` | `#F5F3FF` | Metin; zemine karşı kontrast en az 7:1 |

Her kategori kendine ait bir vurgu rengi taşır (kart kenarı ve simge): Python mavi, JavaScript sarı, SQL turuncu, Ağ ve Güvenlik yeşil, Algoritma pembe.

**Tipografi**

- Başlık ve sayılar: Space Grotesk (kalın, geniş aralıklı).
- Gövde: Inter. Kod parçaları: JetBrains Mono.
- Soru metni mobilde en az 22 px, şıklar en az 18 px; 5 saniyede hızlı okunabilirlik önceliklidir.

**Hareket ve geri bildirim**

- Süre çubuğu soru ekranının üstünde tam genişlikte durur; yeşil → sarı → kırmızıya dönerek azalır, son 2 saniyede hafif titrer.
- Doğru şık yeşil parlar, yanlış seçim kısa bir sarsılma ile kırmızı olur ve doğru şık ayrıca gösterilir.
- Sorular arası geçiş 200–300 ms kayma animasyonudur; toplam bekleme 1 saniyeyi geçmez.
- Sonuç ekranında puan 0'dan hedefe sayılarak artar; ilk 3'e girenlerde konfeti çıkar.
- Seri ve "combo" göstergesi (üst üste doğru cevap) yalnızca görsel motivasyondur, puanı etkilemez.
- Ses efektleri isteğe bağlıdır ve varsayılan olarak kapalıdır.

**Yerleşim ilkeleri**

- Mobil önce (360 px alt sınır); masaüstünde içerik ortada, en fazla 640 px genişlikte.
- Şık butonları tek sütun, en az 56 px yükseklik, başarlı dokunma alanı.
- Soru ekranında başka bağlantı veya menü yoktur; dikkat yalnızca soru ve sürededir.
- Koyu tema varsayılandır; ilk sürümde açık tema yoktur.

## 11. Repolar, geliştirme ortamı, test ve dağıtım

Proje iki bağımsız repodan oluşur; ikisi de yalnızca API sözleşmesi üzerinden konuşur.

| Repo | İçerik | Teknoloji |
| --- | --- | --- |
| `rapidquiz-backend` | REST API, admin paneli, soru seed'leri | Python 3.14, Django 5.2 LTS, Django REST Framework 3.18, PostgreSQL 18 |
| `rapidquiz-frontend` | Web arayüzü | Vue 3.5, Vite 8, TypeScript, Node.js LTS |

**Backend klasör yapısı (özet)**

```text
rapidquiz-backend/
  config/            # settings (base/dev/prod), urls, wsgi
  apps/quiz/
    models.py        # Category, Question, Choice, Game, GameQuestion, Score
    serializers.py
    views.py         # ince görünümler
    services/        # scoring.py, game_flow.py (iş kuralları burada)
    management/commands/  # seed_questions, check_questions, expire_games
    fixtures/        # 5 kategori, 200 soru (JSON)
  tests/
  docker-compose.yml
  requirements/ (base.txt, dev.txt)
```

**Yerel geliştirme**

- `docker compose up` PostgreSQL ve API'yi birlikte başlatır; Vue geliştirme sunucusu (`npm run dev`) API'ye `VITE_API_URL` ile bağlanır.
- Ortam değişkenleri: `DJANGO_SECRET_KEY`, `DATABASE_URL`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `DJANGO_DEBUG`. Her repoda `.env.example` bulunur.
- Zamanla ilgili iş çok önemli olduğu için puanlama ve süre mantığı `services/` içinde saf fonksiyonlar olarak yazılır ve saat enjekte edilebilir.
- Zamanlanmış görev: `expire_games` komutu 30 dakikadan eski, bitmemiş oyunları `expired` yapar (cron veya Celery beat gerekmez, platform zamanlayıcısı yeter).

**Test stratejisi**

- Backend: pytest-django ile puan formülü (sınır değerler: 0 ms, 5000 ms, 5500 ms), oyun durum makinesi, API sözleşmesi ve "doğru cevap sızmaz" testi. Hedef kapsama %85.
- Frontend: Vitest ile bileşenler ve store; Playwright ile uçtan uca: kategori seç → 20 soru → isim gir → skor tablosu.
- CI (GitHub Actions): her pull request'te lint, tip kontrolü ve testler; yeşil olmadan birleştirme yapılmaz.

**Dağıtım**

- Her iki repo DigitalOcean App Platform'da yayınlanır; Docker imajı, uygulama tanımları, ortam değişkenleri ve kontrol listesi bir sonraki bölümdedir.

## 12. Docker ve DigitalOcean dağıtımı

Web, DigitalOcean App Platform'da static site; API, Docker imajından çalışan servis olarak yayınlanır; veri DigitalOcean'ın yönetilen PostgreSQL servisindedir. İki repo, iki ayrı App Platform uygulamasıdır.

*Diagram: Web statik site, API Docker servisi olarak çalışır (DigitalOcean dağıtım düzeni · 1 static site, 1 servis, 2 iş, 1 veritabanı)*

Kullanıcı hem web'e hem API'ye HTTPS ile bağlanır; migrasyon ve zamanlanmış işler API ile aynı imajı ve aynı veritabanı bağlantısını kullanır.

**Dağıtım düzeni**

| Parça | App Platform bileşeni | Repo | Ayar |
| --- | --- | --- | --- |
| Web | Static site | `rapidquiz-frontend` | Derleme: `npm ci && npm run build`, çıktı: `dist`. Bulunamayan adresler `index.html`'e düşer (Vue Router) |
| API | Servis (Dockerfile) | `rapidquiz-backend` | gunicorn, iç port 8080, sağlık kontrolü `/api/v1/health/` |
| Migrasyon | Job, PRE\_DEPLOY | `rapidquiz-backend` | Her dağıtımdan önce `migrate` çalışır; başarısız olursa yeni sürüm yayına alınmaz |
| Süresi dolan oyunlar | Job, SCHEDULED | `rapidquiz-backend` | `expire_games` komutu her 15 dakikada |
| Veritabanı | Yönetilen PostgreSQL 18 |  | Production'da ayrı cluster, staging'de geliştirme veritabanı |

**Backend Dockerfile**

```dockerfile
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements/base.txt requirements/base.txt
RUN pip install -r requirements/base.txt

COPY . .
RUN DJANGO_SETTINGS_MODULE=config.settings.prod \
    DJANGO_SECRET_KEY=build-only \
    DATABASE_URL=postgres://build:build@localhost/build \
    python manage.py collectstatic --noinput

RUN useradd --create-home appuser && chown -R appuser /app
USER appuser

EXPOSE 8080
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8080", "--workers", "1", "--threads", "8", "--access-logfile", "-"]
```

- Bağımlılıklar koddan önce kopyalanır; kod değişince yalnızca son katman yeniden derlenir.
- `psycopg[binary]` kullanılır, bu yüzden imajda derleme araçları gerekmez.
- `collectstatic` imaj üretilirken çalışır; sahte değerler yalnızca bu adım içindir ve veritabanına bağlanılmaz. Statik dosyaları WhiteNoise sunar.
- Konteyner root olmayan kullanıcıyla çalışır, loglar stdout'a yazılır.
- Konteyner dosya sistemi geçicidir: kalıcı veri yalnızca veritabanındadır, dosya yükleme özelliği yoktur.
- `.dockerignore` içinde `.git`, `.env`, `__pycache__`, `*.pyc`, `venv` bulunur; gizli bilgi imaja girmez.

**Yerel geliştirme (docker-compose.yml)**

```yaml
services:
  db:
    image: postgres:18
    environment:
      POSTGRES_DB: rapidquiz
      POSTGRES_USER: rapidquiz
      POSTGRES_PASSWORD: rapidquiz
    ports: ["5432:5432"]
    volumes: ["pgdata:/var/lib/postgresql"]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U rapidquiz"]
      interval: 5s
      retries: 10
  api:
    build: .
    command: python manage.py runserver 0.0.0.0:8000
    env_file: .env
    environment:
      DATABASE_URL: postgres://rapidquiz:rapidquiz@db:5432/rapidquiz
    ports: ["8000:8000"]
    volumes: [".:/app"]
    depends_on:
      db:
        condition: service_healthy
volumes:
  pgdata:
```

Bu dosya yalnızca yerel geliştirme içindir; parolalar örnektir ve production'da kullanılmaz.

**Ortam değişkenleri (API)**

| Değişken | Değer | Tür |
| --- | --- | --- |
| `DJANGO_SETTINGS_MODULE` | `config.settings.prod` | Genel |
| `DJANGO_SECRET_KEY` | Rastgele, en az 50 karakter | Gizli (SECRET) |
| `DATABASE_URL` | `${db.DATABASE_URL}` (App Platform doldurur, SSL ister) | Genel, çalışma zamanı |
| `ALLOWED_HOSTS` | API alan adı | Genel |
| `CORS_ALLOWED_ORIGINS` | Web alan adı, örn. `https://rapidquiz.app` | Genel |
| `CSRF_TRUSTED_ORIGINS` | API alan adı (admin girişi için) | Genel |
| `DJANGO_DEBUG` | `False` | Genel |

Web tarafında tek değişken vardır: `VITE_API_URL` (derleme zamanında verilir, çünkü Vite değeri derlenen dosyaya yazar).

**Üretim için Django ayarları**

- TLS'i platform sonlandırır: `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")`, `SECURE_SSL_REDIRECT = True`, güvenli çerez bayrakları açık. İlk dağıtımda yönlendirme döngüsü olmadığı doğrulanır.
- `DATABASES` değeri `dj-database-url` ile `DATABASE_URL`'den okunur; `conn_max_age=60` ve `ssl_require=True` kullanılır.
- WhiteNoise ara katmanı ve sıkıştırılmış, hash'li statik dosya depolaması açılır.
- `/api/v1/health/` veritabanına basit bir sorgu atar. İlk dağıtımda `ALLOWED_HOSTS` yüzünden 400 dönmediği doğrulanır.
- `python manage.py check --deploy` CI'da çalışır ve uyarısız geçmelidir.

**App Platform uygulama tanımı: API (`.do/app.yaml`)**

```yaml
name: rapidquiz-backend
region: fra
databases:
  - name: db
    engine: PG
    version: "18"
    production: false   # production'da true ve cluster_name verilir
services:
  - name: api
    github:
      repo: <hesap>/rapidquiz-backend
      branch: main
      deploy_on_push: true
    dockerfile_path: Dockerfile
    http_port: 8080
    instance_size_slug: apps-s-1vcpu-0.5gb
    instance_count: 1
    health_check:
      http_path: /api/v1/health/
    envs:
      - key: DJANGO_SETTINGS_MODULE
        value: config.settings.prod
      - key: DJANGO_SECRET_KEY
        type: SECRET
        value: <gizli-deger>
      - key: DATABASE_URL
        scope: RUN_TIME
        value: ${db.DATABASE_URL}
      - key: ALLOWED_HOSTS
        value: api.rapidquiz.app
      - key: CORS_ALLOWED_ORIGINS
        value: https://rapidquiz.app
jobs:
  - name: migrate
    kind: PRE_DEPLOY
    github:
      repo: <hesap>/rapidquiz-backend
      branch: main
    dockerfile_path: Dockerfile
    run_command: sh -c "python manage.py migrate --noinput && python manage.py seed_questions --if-empty"
    # envs: servisle aynı DJANGO_* ve DATABASE_URL değişkenleri
  - name: expire-games
    kind: SCHEDULED
    schedule:
      cron: "*/15 * * * *"
      time_zone: Europe/Istanbul
    github:
      repo: <hesap>/rapidquiz-backend
      branch: main
    dockerfile_path: Dockerfile
    run_command: python manage.py expire_games
    # envs: aynı değişkenler
```

`seed_questions --if-empty` komutu yalnızca soru tablosu boşken çalışır; böylece admin panelinden yapılan düzenlemeler sonraki dağıtımlarda ezilmez.

**App Platform uygulama tanımı: Web**

```yaml
name: rapidquiz-frontend
region: fra
static_sites:
  - name: web
    github:
      repo: <hesap>/rapidquiz-frontend
      branch: main
      deploy_on_push: true
    build_command: npm ci && npm run build
    output_dir: dist
    catchall_document: index.html
    envs:
      - key: VITE_API_URL
        scope: BUILD_TIME
        value: https://api.rapidquiz.app/api/v1
```

Node.js sürümü `package.json` içindeki `engines.node` alanıyla sabitlenir. Yukarıdaki alanlar DigitalOcean'ın app spec belgesine göredir; ilk kurulumda tanım dosyaları platformun doğrulamasından geçirilir.

**Alan adları ve ortamlar**

- Web `rapidquiz.app`, API `api.rapidquiz.app` (örnek adlar). İki bileşene App Platform ayarlarından özel alan adı eklenir; sertifikayı platform yönetir, DNS kaydı DigitalOcean DNS'te veya mevcut sağlayıcıda tutulur.
- İki ortam vardır: staging (`develop` dalı, geliştirme veritabanı) ve production (`main` dalı, ayrı cluster). Her ortam ayrı App Platform uygulamasıdır ve gizli anahtarlar paylaşılmaz.
- `deploy_on_push` her `main` commit'ini yayına aldığı için `main`'e yalnızca CI yeşilse birleştirme yapılır (branch protection).

**Veritabanı ve yedek**

- Production için ayrı yönetilen cluster kullanılır; erişim yalnızca API uygulamasına açılır (trusted sources).
- Yönetilen cluster günlük otomatik yedek alır; yayından önce bir kez geri yükleme provası yapılır.
- Bağlantı sayısı düşüktür (instance başına en fazla gunicorn thread sayısı); yük artarsa connection pool açılır.

**Ölçekleme ve izleme**

- API durumsuzdur, oyun durumu veritabanındadır; yük artarsa `instance_count` artırılır. Başlangıç boyutu `apps-s-1vcpu-0.5gb` olup metriklere göre büyütülür.
- Gunicorn tek worker ve 8 thread ile çalışır: hız sınırı sayaçları ve skor tablosu önbelleği süreç belleğindedir, birden fazla worker sınırları o oranda gevşetir. `instance_count` artırılırsa ortak önbellek (ör. Redis) eklenir.
- Loglar stdout'tan App Platform log ekranına akar. CPU, bellek ve hata oranı için uyarı tanımlanır; ayrıca dışarıdan bir uptime kontrolü `/api/v1/health/` adresini izler.
- Skor tablosunun 10 saniyelik önbelleği her instance'ta bellek içi tutulur; birden fazla instance'ta en fazla 10 saniyelik fark kabul edilir.

**Dağıtım kontrol listesi**

- [ ] `docker build` ve `docker run` yerelde çalışıyor, `/api/v1/health/` 200 dönüyor.
- [ ] `python manage.py check --deploy` uyarısız geçiyor.
- [ ] Pre-deploy migrasyon job'ı staging'de başarılı.
- [ ] Web'den API'ye istek CORS hatası vermiyor.
- [ ] `/game/.../q/3` gibi adresler doğrudan açılınca 404 vermiyor.
- [ ] Admin paneli HTTPS üzerinden açılıyor ve CSS yükleniyor.
- [ ] Soru seed'i yüklendi; her kategoride 40 aktif soru var (`check_questions`).
- [ ] Veritabanı yedeğinin geri yükleme provası yapıldı.
- [ ] Alan adları ve sertifikalar aktif.

Kaynak: [DigitalOcean App Platform app spec](https://docs.digitalocean.com/products/app-platform/reference/app-spec/).

## 13. Mobil hazırlık, yol haritası ve açık konular

**Mobil uygulamaya hazırlık**

Mobil teknoloji (Flutter, React Native veya Capacitor) sonraya bırakıldı. Backend bu karardan bağımsız olacak şekilde tasarlandı:

- API oturum çerezine ve CSRF'ye bağlı değildir; kimlik doğrulama `Authorization` başlığıyla yapılır.
- API sürümü adreste (`/api/v1/`) taşınır; mobil uygulamalar mağazada güncellenene kadar eski sürüm çalışmaya devam eder. Yeni alanlar eklemek geçerli, mevcut alanları değiştirmek yeni sürüm gerektirir.
- OpenAPI şeması mobil ekip için tek kaynaktır; istemci kodu bu şemadan üretilebilir.
- `client_type` alanı sayesinde web ve mobil oyunlar istatistikte ayrılır.
- Süre ve puan sunucuda hesaplandığı için iki istemci aynı sonucu verir; mobilde ek bir kural yazılmaz.
- Renk ve tipografi jetonları (bölüm 10) iki platformda ortak kullanılır.
- Mobil sürüm için ek bir minimum sürüm kontrolü: `GET /api/v1/config/` üzerinden `min_app_version` verilebilir (ileride eklenecek).

**Yol haritası**

1. **Hazırlık:** Repoların açılması, Docker ve CI iskeleti, Django ve Vue projelerinin başlatılması.
2. **Backend:** Modeller, 200 soruluk seed verisi, oyun akışı ve puanlama servisi, API uçları, testler.
3. **Frontend:** Tema, sayfalar, yönlendirme koruyucusu, süre çubuğu, skor tablosu.
4. **Entegrasyon:** Uçtan uca testler, hile senaryoları, performans ve erişilebilirlik kontrolü.
5. **Yayın:** Production ortamı, alan adı, yedekleme, izleme.
6. **Mobil:** Teknoloji kararı, mobil istemci geliştirme (API değişmeden).

**Açık konular**

- [ ] Mobil teknoloji kararı (Flutter, React Native, Capacitor).
- [ ] 200 sorunun yazımı ve doğrulanması: ben taslak yazabilirim, siz gözden geçirirsiniz.
- [ ] Alan adının seçilmesi ve DigitalOcean'a bağlanması (platform kararı verildi: App Platform).
- [ ] Logo ve uygulama simgesi (ilk sürümde metin tabanlı logo öneriyorum).
- [ ] Skor tablosu kategori bazlı mı kalsın, yoksa genel bir tablo da eklensin mi?
- [ ] Google Analytics veya benzeri bir izleme araçı kullanılsın mı?
