# Kaptan sorun giderme

Her durumda sıra aynıdır: `K durum` → `K olaylar` → `K loglar` → gerekirse pod içinde `K calistir`.

## Deploy olmuyor

**Panelde Deploy düğmesi gri.** Paket (SKU) seçilmemiştir. Katalog ve "Pod Dağıtımı" ekranında hiçbir paket ön seçili gelmez. Kaynak adımında bir paket kartına tıklanınca Deploy etkinleşir. Kart soluksa paket tükenmiştir (`sold_out`).

**API: `Serbest kaynak (SKU'suz) dağıtım artık desteklenmiyor`.** Eski örnekler (dokümandaki `cpu_request`/`memory_limit` örneği dahil) artık çalışmaz. `GET /skus/catalog` ile `sellable: true` olan bir `sku_code` seç ve gövdeye ekle.

**Paket tükenmiş.** Katalogda `blocked_reasons: ["sold_out"]`. Seçenekler: aynı aileden başka paket (ör. `h200-1g18` yerine `h200-1g35`), CPU paketi, ya da `K bekleme-listesi <sku>`. Stok dakikalar içinde değişebilir.

**`Bu projenin depolama kotası yetersiz`.** Volume'ler proje kotasına sayılır. `K volumeler` ile listele. Hangi volume'ün silineceğine kullanıcı karar verir; silinen veri geri gelmez. Alternatif: kotası boş başka bir projede çalışmak.

**Bakiye sıfır.** Yeni dağıtım engellenir, çalışan pod'lar askıya alınır. `K bakiye`. Yükleme panelden (havale/EFT ya da kart) yapılır; bakiye gelince askıya alınan pod'lar geri döner. Hoş geldin bakiyesi yalnızca küçük denemeler içindir; GPU paketleri saatte 1-5 USD civarındadır (`K katalog`).

**Hesap/e-posta.** Kayıttan sonra e-posta doğrulanmadan tam erişim yoktur. Bakiye yükleme için firma bilgisi ve KYB gerekir; deneme için gerekmez.

**`Could not resolve namespace ... Bu projeye erişiminiz yok`.** `tenant_id` yanlış ya da kullanıcı o projenin üyesi değil. `K projeler`. Kurumsal hesaplarda proje erişimini şirket owner/admin verir.

**Zone hatası.** Doküman örneği `tr-ist1` der; canlı zone `K zonlar` ile görülür (Aralık 2026: `isnet-tr1`).

**İmaj güvenlik taraması dağıtımı engelliyor.** Platform imajı tarar. Daha güncel bir imaj etiketi dene. Taramayı atlamak (`?skip_security_scan=true`) yalnızca kullanıcının açık onayıyla.

## Pod açıldı ama çalışmıyor

**Durum `Completed` / sürekli yeniden başlıyor.** Konteynerin ana süreci bitmiş. `python`, `ubuntu` ve `pytorch` imajları kendi başına bir şey çalıştırmaz: `--acik-tut` (`sleep infinity`) ya da `--komut` ile uzun süren bir süreç ver.

**`ImagePullBackOff`.** İmaj adı/etiketi yanlış ya da özel registry. `K olaylar`. Docker Hub adını tam yaz (`pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime`).

**`OOMKilled`.** Paket belleği yetmedi. Daha büyük paket ya da daha küçük batch.

**İlk dakikalarda port cevap vermiyor.** Platform, komuttan önce kök hazırlığı çalıştırır (`apt-get update && apt-get install sudo curl`). İnterneti kapalı Debian/Ubuntu tabanlı imajda apt zaman aşımına kadar bekler ve uygulama 2-3 dakika geç başlar. Bekle; acele edip pod'u silme.

**`/data` yok.** Volume bağlanmamış: ya istenmedi ya da kota dolu olduğu için sessizce atlandı (`K durum` → `pvc_id: null`). Volume çalışan pod'a sonradan eklenmez. Veriyi kurtar (`al`), pod'u sil, volume ile yeniden aç.

**Pod yeniden başladı, kurduğum paketler gitti.** Konteyner diski (`/`, `/tmp`, `/workspace` volume değilse) yeniden başlatma, uyutma ve durdurmada silinir. Ortamı volume üzerinde tut (`python -m venv /data/venv`, `pip install --cache-dir /data/pip-cache`) ya da `/data/setup.sh` yazıp her açılışta çalıştır.

**GPU görünmüyor.** CPU paketi seçilmiş ya da imaj CUDA'sız. `K calistir "nvidia-smi -L"`. MIG paketinde tek bir MIG cihazı görünür; bir model iki dilime bölünemez.

**`pip install` asılı kalıyor.** İnternet çıkışı kapalı. `allow_internet_egress` sonradan açılmaz: pod'u `--internet` ile yeniden aç. Şirket genelinde internet kapalıysa (`GET /companies/me` → `internet_access`) bu bayrak da işe yaramaz; şirket yöneticisi panelden talep eder.

## Komut ve aktarım

**`calistir` "yanıt vermedi".** İstek 300 sn sınırını aştı ya da ağ koptu. Komut pod'da hâlâ çalışıyor olabilir. Yeniden göndermek ikinci bir kopya başlatır. Önce bak: `K calistir "ps aux | grep '[t]rain'"`. Gerekirse durdur ve `arkaplan` ile başlat.

**`pkill -f "python train.py"` kendi kabuğunu öldürdü.** Desen, komutu çalıştıran `sh -c` satırıyla da eşleşir. Kendini eşleştirmeyen desen kullan: `pkill -f "[t]rain\.py"`. Önce `pgrep -af` ile listele.

**`izle` hep `[sürüyor]` diyor.** İş gerçekten sürüyor olabilir (`ps`). Pod yeniden başladıysa `/tmp` altındaki log ve süreç gitmiştir; volume'lü pod'da loglar `/data/log`'dadır.

**Aktarım yavaş ya da 429.** `/exec` dakikada 20 istek sınırlıdır; araç bekleyip devam eder. Dosyaları `tar czf` ile birleştir. Büyük veri ve modelleri pod içinden internetten çek.

**Login 429 kilidi.** Art arda login denemesi hesabı yarım saati aşan süre kilitleyebilir. Bekle. Araç token'ı `~/.cache/kaptan/token.json`'da tutar ve süresi dolunca refresh token kullanır; her komutta login olmaz.

## Dış erişim ve arayüz

### Arayüz açılmıyor: teşhis sırası

Ağ katmanına (nginx, ek proxy pod'u, port değiştirme) dokunmadan önce sorunun hangi katmanda olduğunu bul. Her adım bir öncekini dışarıda bırakır:

1. **Pod ayakta mı?** `K durum` → `Running`, `restart_count` artmıyor. Artıyorsa `K loglar` / `K olaylar` (OOMKilled, eksik env, çöken komut).
2. **Uygulama pod'un içinde cevap veriyor mu?** `K calistir "wget -qSO- -T5 http://127.0.0.1:PORT/ 2>&1 | head -20"` (yoksa `curl -sv`, o da yoksa `python3 -c 'import urllib.request ...'`). Cevap yoksa sorun uygulamada: logu oku; uygulama `127.0.0.1` dinliyorsa `0.0.0.0` yap.
3. **Relay doğru pod'a gidiyor mu?** `K erisim` ile yeni bağlantı üret, **yeni bir gizli pencerede** aç. Normal pencerede çalışmayıp gizlide çalışıyorsa başka bir pod'un çerezi kalmıştır.
4. **Sayfa açılıyor ama giriş/sonraki adım bozuluyor mu?** Tarayıcı adres çubuğuna bak: `...kaptan.isnet.net.tr` bir adrese gittiyse uygulama relay'in ilettiği iç adrese yönlendiriyordur. Önce public/base URL ayarını `https://kptnpods.isnet.net.tr` yap (ayarın adı uygulamanın dokümanında: "public URL", "base URL", "site URL", "external URL"). Web çatısının kendi yönlendirmeleri (sonu `/`'siz adresler) bu ayarı dinlemez; onlar için `K relay-duzelt`. Ayrıntı: `relay-duzeltme.md`.
5. **Giriş 500 ya da boş sayfa veriyorsa** sorun yine uygulamada: logda veritabanı/migration hatası ara. Aynı isteği pod'un içinden at (`curl -s localhost:PORT/...`); içeride de aynı hata dönüyorsa relay'le ilgisi yoktur.

Örnek (LiteLLM): arayüz açılıyordu, giriş 500 veriyordu (veritabanı tabloları kurulmamıştı); düzeltilince giriş iç adrese yönlendirdi (`PROXY_BASE_URL` ile çözüldü); sonra `/ui` → `/ui/` yönlendirmesi yine iç adrese gitti (`relay-duzelt` ile çözüldü). Ayrıntı: `donusturme.md`, `relay-duzeltme.md`.

**401 `Missing kaptan_subdomain / kaptan_token`.** Bağlantı açılmamış, çerez 8 saati doldurmuş ya da istemci çerez tutmuyor. `K erisim` ile yeni bağlantı. Programlardan erişimde iki sorgu parametresini her istekte gönder (`api.md` → relay).

**502/504 ya da bağlantı yok.** Uygulama `127.0.0.1` dinliyor ya da henüz başlamadı. `0.0.0.0`'a bind et (`--host 0.0.0.0`, `--bind 0.0.0.0`).

**Kök adres 404.** API servislerinde (Chroma, PocketBase, laya) normaldir; uygulamanın asıl yolunu dene (`/docs`, `/_/`, `/api/...`).

**Veritabanına dışarıdan bağlanamıyorum.** Relay yalnızca HTTP/WS taşır. Veritabanını aynı projedeki başka bir pod'dan `<pod>-svc:<port>` ile kullan ya da önüne bir HTTP API koy.

**Bir pod diğerine ulaşamıyor.** Hedef pod `ports` ile açılmamış olabilir (servis oluşmaz). `<pod-adı>-svc:<port>` biçimini kullan; iki pod aynı projede olmalı.

## LLM

**Boş cevap / `content: null` / `finish_reason: length`.** Qwen3 düşünme modunda `max_tokens` bütçesini düşünmeye harcar. `enable_thinking: false` gönder (araçta varsayılan) ya da `max_tokens` değerini yükselt (uzun yazım görevlerinde ≥14000).

**429.** Eşzamanlı istekler sınırlı; sıralı gönder.

**Uzun belge yavaş.** 8K token'lık istemde ilk token onlarca saniye sürebilir. Belgenin tamamını vermek yerine embedding + reranker ile ilgili parçaları seç.
