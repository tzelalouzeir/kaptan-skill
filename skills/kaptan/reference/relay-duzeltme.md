# Relay arkasında iç adrese yönlendiren uygulamalar (nginx düzeltmesi)

## Belirti

Arayüz açılıyor, ama giriş yaptıktan sonra ya da bir menüye tıklayınca tarayıcı `http(s)://<pod>-<hash>.kaptan.isnet.net.tr/...` adresine gidiyor ve "siteye ulaşılamıyor" diyor. Adres çubuğunda `kptnpods.isnet.net.tr` yerine `kaptan.isnet.net.tr` görünür; bazen sonunda `:4000` gibi bir port da olur.

## Sebep

Relay (`kptnpods.isnet.net.tr`) isteği pod'a iletirken `Host` başlığını pod'un **iç** adresiyle değiştirir. Uygulama mutlak yönlendirme (`Location: http://<Host>/...`) üretirse bu iç adresi kullanır; iç adres dışarıdan çözülmez. Bunu yapan iki ayrı mekanizma vardır:

1. **Uygulamanın kendi yönlendirmeleri** (giriş sonrası, OAuth dönüşü, e-posta linkleri). Çoğu uygulamada bir "public/base URL" ayarı vardır: `https://kptnpods.isnet.net.tr`. Önce bunu ayarla (LiteLLM: `PROXY_BASE_URL`).
2. **Web çatısının otomatik yönlendirmeleri**: sonu `/` ile bitmeyen adresi `/`'li adrese yönlendirme (Starlette/FastAPI, Express static, Django `APPEND_SLASH`...). Bunlar base URL ayarını dinlemez. LiteLLM'de giriş ayarı düzeldikten sonra `/ui` → `http://<iç-adres>/ui/` yönlendirmesi kaldı. Çözüm aşağıdaki nginx pod'u.

## Teşhis (kanıtla, sonra düzelt)

Tarayıcıdaki adresi kullanıcıdan iste ya da yönlendirmeyi kendin gör. Bağlantı token içerir; dosyadan oku, ekrana basma:

```bash
K erisim --pod APP                       # ~/.config/kaptan/erisim-APP.url
U=$(cat ~/.config/kaptan/erisim-APP.url); R=https://kptnpods.isnet.net.tr; J=$(mktemp)
curl -s -o /dev/null -b $J -c $J "$U"                    # relay çerezlerini al
for p in / /ui /login /admin; do printf '%s ' $p; curl -s -b $J -o /dev/null -w '%{http_code} %{redirect_url}\n' "$R$p"; done
```

`redirect_url` içinde `kaptan.isnet.net.tr` görüyorsan teşhis doğrudur. `kptnpods.isnet.net.tr` ya da göreli adres görüyorsan sorun başka yerdedir; `sorun-giderme.md` → "Arayüz açılmıyor" sırasına dön.

## Çözüm A: önüne nginx pod'u (önerilen, her imajda çalışır)

```bash
K relay-duzelt --pod APP --port 4000      # APP-relay adlı nginx pod'u (cpu.std-1, ~$0.006/saat)
K erisim --pod APP-relay                  # kullanıcı artık BU bağlantıyı kullanır
```

Şablonla birlikte: `K sablon-ac SLUG --ad APP --relay-duzelt`.

Ne yapar: `nginx:1.31.4` imajıyla bir pod açar, `APP-svc:PORT`'a proxy'ler ve iç adrese giden `Location` başlıklarını göreli adrese çevirir. Yapılandırma `kaptan.py` içindeki `relay_nginx_conf()`'tadır. Önemli satırlar:

```nginx
user root;                                 # bazı imajlarda nginx kullanıcısı yok
absolute_redirect off;                     # yoksa nginx göreli adresi kendi host:port'uyla yine mutlak yapar
proxy_set_header Host $host;
proxy_redirect ~^https?://[^/]+\.kaptan\.isnet\.net\.tr(?::\d+)?(/.*)$ $1;
proxy_set_header Upgrade $http_upgrade;    # WebSocket
proxy_buffering off;                       # akış (SSE, LLM yanıtları)
```

Koşullar:

- Hedef pod **`ports` ile** açılmış olmalı (servis `APP-svc` yalnızca o zaman oluşur). Hedefin kendisini dışarı açmaya (`expose_ingress`) gerek yoktur.
- İki pod aynı projede olmalı.
- Uygulama `0.0.0.0` dinlemeli.

## Çözüm B: nginx'i uygulama pod'unun içine koymak

Pod sayısı artmaz, ama imajın paket yöneticisi olmalı ve uygulamanın portunu değiştirmen gerekir. Uygulamayı başka bir porta (ör. 4001) al, nginx'i `web_port`'ta (4000) dinlet, yapılandırmayı `files` ile ver ve komutta önce nginx'i başlat:

```json
"files": [{"path": "/etc/kaptan-nginx.conf", "content": "<relay_nginx_conf('127.0.0.1:4001', 4000) çıktısı, 'daemon' satırı olmadan>"}],
"command": ["sh", "-lc", "apk add --no-cache nginx >/dev/null 2>&1 || (apt-get update && apt-get install -y nginx) >/dev/null 2>&1; nginx -c /etc/kaptan-nginx.conf && exec uygulama --port 4001"]
```

LiteLLM'de canlı denendi. Ancak her imajda paket kurmak gerektiği için A'yı tercih et.

## Hata çıkarsa

| Belirti (log / davranış) | Sebep | Çözüm |
|---|---|---|
| `nginx: [emerg] getpwnam("nginx") failed`, pod sürekli yeniden başlıyor | İmajda (ör. Wolfi tabanlı LiteLLM) `nginx` kullanıcısı yok | Yapılandırmanın başına `user root;` (`relay-duzelt` ekler) |
| Yönlendirme hâlâ iç adrese gidiyor ama sonunda `:4000` var | nginx göreli adresi kendi host:port'uyla yine mutlak yaptı | `absolute_redirect off;` |
| Yönlendirme hâlâ iç adrese gidiyor, port yok | Kullanıcı uygulamanın kendi bağlantısını açıyor, nginx'inkini değil | `K erisim --pod APP-relay`; gizli pencerede aç |
| `host not found in upstream "APP-svc"`, nginx pod'u yeniden başlıyor | Hedef pod `ports` olmadan açılmış, adı yanlış ya da başka projede | Hedefi `ports` ile yeniden aç; adı `K podlar` ile kontrol et |
| 502 Bad Gateway | Uygulama henüz başlamadı, port yanlış ya da `127.0.0.1` dinliyor | `K loglar --pod APP`; içeriden `wget -qO- http://127.0.0.1:PORT/` |
| 413 Request Entity Too Large | Yükleme 1 GiB'tan büyük | `client_max_body_size`'ı büyüt (Çözüm B ya da yapılandırmayı elle ver) |
| Canlı sohbet/WebSocket kopuyor | Upgrade başlıkları ya da zaman aşımı | `relay-duzelt` yapılandırması upgrade'i ve 1 saatlik zaman aşımını içerir; uygulamanın kendi WS yolunu kontrol et |
| `files` ile gelen dosya değiştirilemiyor (`Device or resource busy`) | `files` pod'a bağlanmış (mount) gelir, yerinde düzenlenmez | Kalıcı değişiklik için pod'u silip yeniden aç. Deneme için kopyasını `/tmp`'ye yaz, `nginx -s quit -c /etc/...`, sonra `nginx -c /tmp/x.conf >/dev/null 2>&1` |
| `calistir` ile nginx başlatınca komut hiç dönmüyor | Arka plandaki nginx komutun çıktı kanalını açık tutuyor | Çıktıyı yönlendir: `nginx -c ... >/dev/null 2>&1` ya da `arkaplan` kullan |
| Sayfa açılıyor ama içindeki linkler/varlıklar iç adresi gösteriyor | Uygulama mutlak adresi HTML/JS içine yazıyor (yönlendirme değil) | nginx yalnızca `Location` başlığını düzeltir. Uygulamanın public/base URL ayarını bul. (nginx `sub_filter` ile gövde değiştirmek bu repoda denenmedi) |
| Bekleme döngüsü (`until nc -z db ...`) hiç bitmiyor | İmajda `nc`/`curl`/`getent` yok | `python3 -c "import socket; socket.create_connection(('db-svc', 5432), 3)"` ya da imajda olan bir araç |

## Canlı test kaydı (Aralık 2026)

- Taklit uygulama (`/ui` → `Location: http://<Host>/ui/`): doğrudan bağlantıda `307 http://<pod>-<hash>.kaptan.isnet.net.tr/ui/`; `relay-duzelt` pod'u üzerinden `307 https://kptnpods.isnet.net.tr/ui/` ve takip edince 200.
- LiteLLM v1.90.2 + Postgres + `relay-duzelt`: `/ui`, `/ui/login`, giriş (`303 → https://kptnpods.isnet.net.tr/ui/?login=success`), sonraki sayfa ve API (`/key/list`) relay üzerinden 200.
