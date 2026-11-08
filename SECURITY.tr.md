# Güvenlik politikası

[English](SECURITY.md) · **Türkçe** · [Belgeler](docs/INDEX.md)

## Güvenlik açığı bildirme

Açık ayrıntılarını herkese açık issue'ya yazma. Depo sahibi etkinleştirdikten sonra
**Security** sekmesindeki özel açık bildirimini kullan. Yerel hazırlık bu kanalı
açmadı veya GitHub deposu oluşturmadı. Kanal yoksa saldırı ayrıntısı, anahtar veya
kişisel veri paylaşmadan özel iletişim kanalı iste. Çalışan kanal, yayın koşuludur.
Özel rapora tekrar adımlarını, etkilenen sürümleri, etkiyi ve varsa düzeltme önerisini ekle.

Bildirimlere mümkün olduğunca hızlı dönüş hedeflenir; belirli yanıt süresi taahhüdü
yoktur. Ayrıntıları yayımlamadan önce düzeltme ve koordineli duyuru için zaman tanı.

## Kapsam ve varsayılanlar

Nexus API'si varsayılan olarak `127.0.0.1` üzerinde çalışır. Yerel adrese bağlanmak
anahtar istemez; yerel olmayan bir adrese bağlanmak `NEXUS_API_TOKEN` ayarlanmadıkça
başlangıçta reddedilir ve o durumda her istek anahtarı `Authorization: Bearer <token>`
veya `X-Nexus-Token` olarak taşımalıdır. Portu güvenilmeyen ağa açma. Sağlayıcı
anahtarları Git dışında tutulan `.env` dosyasında olmalıdır.

Yerel adres, Host başlığı denetimi ve CORS kimlik doğrulama veya süreç yalıtımı
değildir: Host başlığını istemci belirler, anahtar ise makine için ortak bir sırdır,
kullanıcı oturumu değildir. Aynı işletim sistemi kullanıcısıyla çalışan başka yerel
programlar API'ye ulaşabilir; anahtar yoksa çağrı da yapabilir. SQLite şifrelenmez;
araç izinleri üçüncü taraf MCP süreçlerini işletim sistemi düzeyinde yalıtmaz.

Dosya sistemi araçları (`local:file.read` ve `local:workspace.*`) yalnızca onaylı
kapsam listesindeki klasörlere dokunur. Geri alınamaz araçlar
(`local:workspace.write`, `local:scope.add`) sunucunun ürettiği onay bileti ister:
istek aç, onayla, sonra bileti tam olarak onaylanan argümanlar için bir kez kullan;
bilet 120 saniye sonra düşer. İstek gövdesindeki `consent` alanı yalnızca bir taleptir,
bir kişinin onayladığının kanıtı değildir. Bilet akışı karışan-vekil (confused deputy)
çağrısını zorlaştırır, ama aynı kullanıcı olarak çalışan bir süreç iki adımı da kendisi
tamamlayabilir. Onayı gerçek bir kullanıcı kimliğine veya yalnızca masaüstü arayüzünün
tuttuğu bir kanala bağlamak bu sürümün kapsamında değildir.

`/web` ve isteğe bağlı Edge sesi üçüncü taraflarla iletişim kurar. Hassas veriler
için kullanmadan önce [gizlilik sınırlarını](docs/PRIVACY.tr.md) incele.
Şu an yalnızca mevcut geliştirme dalı sürdürülür; desteklenen kararlı sürüm serisi yoktur.
