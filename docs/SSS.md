# Sık sorulan sorular

Ayrıntılı teknik sorun giderme: [skills/kaptan/reference/sorun-giderme.md](../skills/kaptan/reference/sorun-giderme.md).

### Deploy düğmesi gri / "Serbest kaynak (SKU'suz) dağıtım artık desteklenmiyor"

Kaptan artık yalnızca **paket (SKU)** ile dağıtım kabul ediyor. Panelde Kaynak adımında bir paket kartına tıkla. API'de gövdeye `sku_code` ekle. Geçerli paketleri `kaptan katalog` listeler. Paket listesi uç noktası (`GET /api/v1/skus/catalog`) resmî API referansında yok.

### Paket "tükendi" (sold_out)

Stok anlık değişir. `kaptan katalog` yalnızca şu an alınabilenleri gösterir; `--hepsi` tükenenleri de listeler. Başka paket seç ya da `kaptan bekleme-listesi <sku>` ile sıraya gir.

### Hangi paketi seçmeliyim?

| İş | Paket ailesi |
|---|---|
| Betik, veri işleme, web uygulaması, LaTeX | `cpu.*` |
| 7B-13B model çıkarımı (4-bit), küçük eğitim | en küçük MIG (`h200-1g18`, ~16 GiB VRAM) |
| Daha büyük model ya da batch | `h200-1g35`, `h200-4g71` |

Bir model iki MIG dilimine bölünemez; tek dilimin belleğine sığmalı.

### Giriş yapamıyorum

- E-postanı doğruladın mı?
- `kaptan kurulum`'u yeniden çalıştırıp bilgileri tekrar gir.
- **429 / çok fazla deneme:** Bir süre bekle. Üst üste denemek kilidi uzatır. Araç token'ı önbelleğe aldığı için normal kullanımda her komutta giriş yapmaz.
- Parolanı unuttuysan panelden "Şifremi unuttum".

### Claude parolamı istiyor mu?

Hayır. Skill, Claude'a parolayı sohbette istememesini söyler. Parolanı yalnızca `kurulum` sihirbazına, kendi terminalinde gir. Yanlışlıkla sohbete yazdıysan panelden değiştir.

### Bilgilerim nerede duruyor?

| Dosya | İçerik | İzin |
|---|---|---|
| `~/.config/kaptan/kaptan.env` | Kullanıcı adı, parola, isteğe bağlı API anahtarı, varsayılan proje | 600 |
| `~/.cache/kaptan/token.json` | Kısa ömürlü erişim token'ı ve yenileme token'ı | 600 |
| `~/.config/kaptan/erisim-<pod>.url` | Dışarı açılan pod'un erişim adresi (token içerir) | 600 |

Hiçbiri internete gönderilmez; yalnızca kaptan.isnet.net.tr ile konuşulur.

### Pod açıldı ama `/data` yok

Proje depolama kotası doluysa Kaptan pod'u açar ama volume'ü sessizce atlar. `kaptan pod-ac` bunu `UYARI_VOLUME_YOK` ile bildirir. `kaptan volumeler` ile kullanılmayan diskleri bul, sil (veri gider), pod'u volume ile yeniden aç.

### `pip install` takılı kalıyor

Pod'un internet çıkışı kapalı. Bu ayar sonradan açılmaz; pod'u internetle (`--internet`) yeniden aç.

### Uygulamam ilk birkaç dakika cevap vermiyor

Platform her pod açılışında önce küçük bir hazırlık (`apt-get install sudo curl`) yapar. İnterneti kapalı pod'da bu birkaç dakika bekletir. Sonra uygulama başlar.

### Uzun eğitim yarıda kesildi

Komut API'si bir isteği en çok 300 saniye bekler. Uzun işler `kaptan arkaplan isim "komut"` ile başlatılmalıdır; iş pod'da sürer, `kaptan izle isim` ilerlemeyi gösterir. Pod yeniden başlarsa konteyner diskindeki her şey (kurulu paketler dahil) silinir. Kalıcı olması gerekenleri `/data`'ya koy.

### Uygulamamın arayüzü dışarıdan açılmıyor

Önce sorunun nerede olduğunu bul; nginx eklemek ya da başka pod açmak genellikle işe yaramaz:

1. Uygulama pod'un içinde cevap veriyor mu? Claude'a "pod'un içinden portu dene" de. İçeride de bozuksa sorun uygulamadadır (log).
2. Bağlantıyı **gizli pencerede** aç. Aynı tarayıcıda başka bir pod'un bağlantısını açtıysan çerezi ezilmiştir; sekmede yanlış uygulama görünür.
3. Girişten sonra adres `...kaptan.isnet.net.tr` olup "siteye ulaşılamıyor" diyorsa uygulamanın public/base URL ayarını `https://kptnpods.isnet.net.tr` yap (LiteLLM: `PROXY_BASE_URL`).

Relay bağlantısı tarayıcıda 8 saat geçerlidir; sonra `kaptan erisim` ile yenile.

### docker-compose.yml'ımı Kaptan'da çalıştırabilir miyim?

Çoğunlukla evet: her servis bir pod olur, pod'lar birbirine `<pod-adı>-svc:<port>` ile ulaşır. Claude'a dosyayı verip "Kaptan'a taşı" demen yeter. Docker soketi, `privileged`, birden çok volume ya da 4 GiB'tan fazla RAM isteyen CPU servisleri doğrudan taşınamaz; Claude bunları baştan söyler. Ayrıntı: [donusturme.md](../skills/kaptan/reference/donusturme.md).

### Açık unuttuğum pod para yakar mı?

Evet, pod çalıştığı sürece saatlik ücret işler. Eklenti her Claude Code oturumunun başında çalışan pod'ları ve saatlik harcamayı hatırlatır (kapatmak için `KAPTAN_HATIRLATMA=0`). Uzun bir işi başlatırken "bitince pod'u uyut" dersen Claude `izle --bitince-uyut` ile takip eder; bunun için bilgisayarının açık kalması gerekir.

### Windows'ta çalışır mı?

Eklenti yolu ve `kaptan.py` Windows'ta çalışır (`python3` yerine `py`). `install.sh` macOS/Linux/WSL içindir.

### Bu resmî bir İşNet ürünü mü?

Hayır, topluluk projesidir. Platform sorularında (fatura, KYB, hesap) resmî doküman: https://kptndocs.isnet.net.tr/docs.
