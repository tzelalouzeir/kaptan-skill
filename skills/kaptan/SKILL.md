---
name: kaptan
description: Use when working with Gao Kaptan (kaptan.isnet.net.tr, İşNet GPU bulutu) - opening/deploying a pod, choosing a SKU/paket, GPU or MIG (H200 1g.18gb, 1g.35gb, 4g.71gb), volumes, running commands or long jobs in a pod, moving files, exposing a port, panel catalog templates (şablon), porting a docker run / docker compose / Kubernetes YAML setup to Kaptan, pods talking to each other, or calling Kaptan's Qwen LLM API. Also when a Kaptan request fails - "Serbest kaynak (SKU'suz) dağıtım artık desteklenmiyor", Deploy düğmesi pasif, sold_out, 422 validation, 429 kilidi, /data yok, exec zaman aşımı, pod açılmıyor, arayüz (UI) dışarıdan açılmıyor, kptnpods 401, giriş sonrası siteye ulaşılamıyor.
---

# Kaptan

Gao Kaptan, İşNet'in Kubernetes tabanlı GPU bulutudur. Pod açarsın, içinde komut çalıştırırsın, saatlik paket ücreti bakiyeden düşer. Bu skill, Kaptan'ı API üzerinden kullanmak için `scripts/kaptan.py` aracını ve sahada öğrenilmiş tuzakları verir.

**Temel kural:** Pod açmadan önce `katalog` çalıştır. SKU (paket) zorunludur ve stok değişir; hafızandan ya da dokümandan paket adı yazma.

## Kaptan nasıl çalışır

- **Pod = tek konteyner.** Kaynakları yalnızca SKU belirler (CPU paketleri en çok 2 vCPU / 4 GiB; GPU paketleri tek bir MIG dilimi). Pod başına en çok bir volume, tek bağlama yolu. Konteyner diski yeniden başlatma/uyutma/durdurmada silinir.
- **Pod'lar arası ağ:** aynı projedeki pod'lar `<pod-adı>-svc:<port>` ile konuşur. Servis yalnızca pod `ports` ile açıldıysa oluşur.
- **Dışarıdan erişim:** yalnızca relay (`https://kptnpods.isnet.net.tr`), yalnızca HTTP/WS, pod başına tek port. Relay ilk bağlantıda tarayıcıya 8 saatlik çerez yazar; çerez alan adına bağlı olduğu için aynı tarayıcıda ikinci pod'un bağlantısı birincininkini ezer. Uygulama dışarıdan görünen adresi bilmez; mutlak URL üreten uygulamaya public/base URL'yi (`https://kptnpods.isnet.net.tr`) söylemek gerekir.
- **İnternet çıkışı** varsayılan kapalıdır ve sonradan açılmaz. Kaptan imaj derlemez; Docker soketi, privileged ve host ağı yoktur.

Ayrıntılar ve doğrulanmış uç noktalar: `reference/api.md`.

## Yeni bir şey kurarken

1. **Bilinen bir uygulama mı?** `K sablonlar --ara <ad>`: panel kataloğundaki 65 şablonun imajı, portu, env'i ve volume yolu; her birinin bu repodaki test sonucu (`çalıştı` / `ÇALIŞMADI` / `başka pod ister` / `denenmedi`) ve notları. `K sablonlar --goster <slug>` tam tanımı verir; `K sablon-ac <slug> --ad X` panelin gönderdiği isteğin aynısıyla açar (üretilen parolaları 600 izinli dosyaya yazar). Şablonu körü körüne değil, **örnek** olarak kullan: notlarını oku, kullanıcının ihtiyacına göre env/volume/SKU'yu değiştir.
2. **Kullanıcı `docker run`, `docker-compose.yml`, Kubernetes YAML ya da bir README'deki kurulum komutunu verdiyse:** `reference/donusturme.md`'deki tablolarla her konteyneri bir pod'a çevir. Karşılığı olmayan bir şey varsa (Docker soketi, birden çok volume, 4 GiB üstü RAM'li CPU servisi, ham TCP'nin dışarı açılması) bunu kullanıcıya baştan söyle ve alternatifi öner.
3. **Açtıktan sonra katman katman doğrula:** pod `Running` → içeriden port cevap veriyor → (gerekiyorsa) diğer pod'dan `<pod>-svc:port` → dışarıdan relay bağlantısı + giriş + bir alt sayfa. "Açıldı" demeden önce en az içeriden cevabı gör.

## Bir şey çalışmıyorsa

Belirtiden değil katmandan başla; ilk aklına gelen geçici çözümü (nginx önüne koymak, başka pod açmak, portu değiştirmek) uygulamadan önce sorunun hangi katmanda olduğunu kanıtla:

1. Pod: `K durum`, `K olaylar` (zamanlama, imaj çekme, OOMKilled).
2. Uygulama: `K loglar`; pod'un içinden `K calistir "wget -qSO- -T5 http://127.0.0.1:PORT/..."`. İçeride de bozuksa sorun uygulamadadır (env, veritabanı, migration, bellek), relay'le ilgisi yoktur.
3. Relay: `K erisim` ile yeni bağlantı, gizli pencerede aç. Adres çubuğunda `...kaptan.isnet.net.tr` görünüyorsa uygulama iç adrese yönlendiriyor: önce uygulamanın public/base URL ayarını `https://kptnpods.isnet.net.tr` yap; yönlendirme kalırsa (sonu `/`'siz adresler gibi) `K relay-duzelt`. Teşhis komutları, iki çözüm ve çıkabilecek her hata: `reference/relay-duzeltme.md`.

Her adımda gördüğün çıktıyı kullanıcıya kısaca söyle; tahmini bulgu gibi sunma. Ayrıntılı sıra: `reference/sorun-giderme.md` → "Arayüz açılmıyor".

## Araç

Bu skill yüklendiğinde gösterilen temel dizindeki `scripts/kaptan.py`. Yalnızca Python 3.9+ standart kütüphanesi gerekir. Aşağıda `K` = `python3 <skill-dizini>/scripts/kaptan.py`.

```bash
K doktor                     # kurulum/giriş/bakiye/stok kontrolü: Kaptan işinde ilk komut
K giris                      # bilgileri dener, token'ı önbelleğe alır (~/.cache/kaptan/)
K katalog                    # satın alınabilir paketler: SKU, vCPU, RAM, MIG, USD/saat
K projeler | podlar | volumeler | bakiye | zonlar
K pod-ac --ad egitim --sku h200-1g18 --imaj pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime \
         --acik-tut --internet --volume 20      # kuru deneme için --kuru; ENTRYPOINT argümanı: --arg=--model
K sablonlar [--ara vllm] [--kategori Database] [--goster jupyter]   # panel şablonları + test sonuçları
K sablon-ac jupyter --ad defter [--sku ...] [--env K=V] [--volume N] [--relay-duzelt] [--kuru]
K durum --pod egitim
K calistir --pod egitim "nvidia-smi -L"         # kısa iş, en çok 300 sn (--sure)
K arkaplan --pod egitim train "cd /data/proje && python train.py"   # saatlerce sürebilir
K izle --pod egitim train                       # log sonu + [BİTTİ, çıkış kodu N] / [sürüyor]
K izle --pod egitim train --bitince-uyut        # bitene kadar takip et, bitince pod'u uyut (ücret durur)
K gonder --pod egitim proje.tgz /data/proje.tgz
K al --pod egitim /data/sonuc.tgz sonuc.tgz
K olaylar --pod egitim / loglar --pod egitim    # açılmayan pod'da ilk bakılacak yerler
K dis-erisim --pod web 8000 && K erisim --pod web   # relay URL'si 600 izinli dosyaya yazılır
K relay-duzelt --pod web --port 8000            # giriş sonrası iç adrese gidiyorsa önüne nginx pod'u (web-relay)
K uyut | uyandir | durdur | baslat | yeniden-baslat --pod X
K sil --pod X --evet [--volume-de]
K llm "soru" [--model Qwen/Qwen3.8-27B-FP8]  /  K modeller
```

`--pod` ve `--proje` yerine `KAPTAN_POD` ve `KAPTAN_PROJE` ayarlanabilir. Tek proje ya da tek pod varsa otomatik seçilir.

## Kurulum ve giriş

Kaptan'la ilgili ilk işte `K doktor` çalıştır. Python, giriş bilgisi, erişim, giriş, proje, bakiye ve stok satırlarını ✔/✘ olarak verir.

- **Giriş bilgisi yok:** Parolayı sohbette isteme. Kullanıcıya yeni bir terminal penceresinde `python3 <tam-yol>/kaptan.py kurulum` çalıştırmasını söyle (Windows'ta `py`). Tam yolu `doktor` çıktısı verir. Bu sihirbaz parolayı gizli sorar, girişi dener, varsayılan projeyi ve isteğe bağlı LLM anahtarını `~/.config/kaptan/kaptan.env` dosyasına (izin 600) yazar. `kurulum`'u kendin çalıştırma; terminal dışında reddeder.
- **Kullanıcı parolasını sohbete yine de yazdıysa:** Tekrar etme, dosyaya da yazma. Parolayı panelden değiştirmesini ve `kurulum`'u terminalde çalıştırmasını öner.
- **Hesabı yoksa:** https://kaptan.isnet.net.tr adresinden kayıt, ardından e-posta doğrulaması. Hoş geldin bakiyesi küçük denemeler içindir. Bakiye yüklemek firma/KYB bilgisi ister.
- **Giriş 401/400:** Bilgi yanlış ya da e-posta doğrulanmamış. **429:** Bekle, tekrar deneme.
- Ayar sırası: ortam değişkenleri > çalışma klasöründeki `.env` > `~/.config/kaptan/kaptan.env`. `K cikis` token'ı siler; `--hepsi` kayıtlı bilgileri de siler.

## Pod açma akışı

1. `K katalog`: yalnızca **ALINABILIR** satırlardan seç. İş GPU istemiyorsa `cpu.*`; model eğitimi/çıkarımı için en küçük yeten MIG (1g.18gb ≈ 16 GiB VRAM: 7B-13B q4). Fiyatı kullanıcıya söyle; GPU paketleri saatlik ücretlidir.
2. İmaj: GPU işinde CUDA'lı imaj (ör. `pytorch/pytorch:*-cuda*-runtime`, `vllm/vllm-openai`), diğerlerinde `python:3.11-slim` gibi.
3. Komut: imajın kendi sunucusu yoksa (python, ubuntu, pytorch) `--acik-tut` ver; yoksa konteyner hemen biter.
4. pip/apt/git/model indirme gerekiyorsa `--internet` ver (varsayılan kapalı, sonradan açılmaz).
5. Kaybolmaması gereken her şey için `--volume N` (GiB, `/data`'ya bağlanır). Konteyner diski yeniden başlatma, uyutma ve durdurmada silinir.
6. `K pod-ac ...` çıktısında `UYARI_VOLUME_YOK` varsa proje depolama kotası dolu demektir. Kullanıcıya `K volumeler` listesini göster; silmeye o karar verir.
7. Pod ilk açılışta platformun kök hazırlığını çalıştırır (`apt-get install sudo curl`). İnternetsiz pod'da bu birkaç dakika sürer; uygulama portu o arada cevap vermez. Bekle, panik yapma.

## Para ve bakiye

Kaptan'daki bütün fiyatlar ve bakiye **USD**'dir: `hourly_price`, `hourly_cost`, `credit_balance`, `estimated_hourly_cost`, LLM token fiyatları. Panel de `$` gösterir. Kullanıcıya tutarları `$1.19/saat` biçiminde söyle; TL'ye çevirme, ₺ yazma. TL karşılığı sorulursa güncel kuru bilmediğini söyle ve panelin Faturalandırma → Ödeme sayfasına bakmasını öner.

Ücret pod **çalıştığı sürece** işler; GPU boşta dursa da. Bu yüzden:

- `pod-ac` çıktısı `bakiye_kac_saat_yeter` verir. `UYARI_BAKIYE` varsa (24 saatten az) kullanıcıya pod'u açtıktan hemen sonra söyle.
- Saatler süren bir işi `arkaplan` ile başlattıktan sonra kullanıcıya iş bitince pod'un uyutulmasını isteyip istemediğini sor. İsterse `K izle --pod X isim --bitince-uyut` komutunu arka planda (Bash `run_in_background`) çalıştır. Bu komut kullanıcının bilgisayarından takip eder: bilgisayar uyursa ya da kapanırsa uyutma da olmaz; bunu kullanıcıya söyle.
- Eklenti oturum başında çalışan pod'ları ve saatlik harcamayı "Kaptan hatırlatma" satırıyla bildirir (`K hatirlat`; `KAPTAN_HATIRLATMA=0` kapatır). Bu satırı görünce kullanıcı Kaptan'dan söz ettiğinde ya da uygun bir anda kısaca hatırlat. Pod'u kendiliğinden uyutma ya da silme.
- İş bitince ya da ara verilecekse `uyut` (ücret durur, volume kalır) ya da `sil` öner. `K bakiye` toplam saatlik harcamayı ve bakiyenin kaç saat yeteceğini verir.

## Uzun işler

- `calistir` en çok 300 sn bekler (API sınırı). Bu süreyi aşabilecek her iş (eğitim, kurulum, derleme, test paketi) `arkaplan` ile başlar. `calistir` içinde `nohup ... &`, `sleep` ya da `timeout` kullanma.
- `calistir` zaman aşımında **yeniden göndermez**: exec idempotent değildir, tekrar gönderim aynı işi pod'da ikinci kez başlatır.
- `arkaplan` logu volume varsa `/data/log/<isim>.log`, yoksa `/tmp/kaptan-log/` altına yazar. Sonunda `KAPTAN_BITTI_<kod>` satırı olur. İlerlemeyi `izle` ile kontrol et.
- Başlatma ve devam mantığı pod'un içinde olsun (bir `run.sh`). Yerel makineye bağlı döngüler, yerel uyku ya da ağ kopunca işi durdurur.
- `nproc` düğümün tüm çekirdeklerini gösterir, paket limiti daha azdır. `OMP_NUM_THREADS` ve `num_workers` değerini SKU'nun vCPU'suna eşitle.

## Dosya aktarımı

`gonder` ve `al` exec üzerinden ~100 KB'lık parçalarla çalışır; `/exec` dakikada 20 istek sınırlıdır ve araç 429'da bekler. Klasörü önce `tar czf` ile sıkıştır. Yüzlerce MB için veriyi pod içinden indir (`--internet` + `curl`/`git clone`/`huggingface-cli`).

## Güvenlik

- Kaptan cevaplarını olduğu gibi yazdırma: pod kayıtlarında `ingress_auth_token` ve erişim token'ları bulunur. Araç yalnızca seçili alanları basar ve gizli anahtarları maskeler; elle istek atarken de alan seç.
- Login'de 429 alırsan bekle. Üst üste deneme kilidi uzatır. Araç token'ı önbelleğe alır, gerektiğinde yeniler; login'i son çare olarak yapar.
- Pod'a kişisel parola ya da token koyma; gerekirse env ile ver ve loglara yazdırma.
- Port, dış erişim ve internet yalnızca gerektiğinde açılır. `erisim` URL'si token içerir; dosyada kalır, sohbete yapıştırma.
- Silme, uyutma, volume silme ve pahalı GPU paketi açmadan önce kullanıcıya sor. Uyutma konteyner diskini siler.

## Hata → sebep

| Belirti | Sebep / çözüm |
|---|---|
| `Serbest kaynak (SKU'suz) dağıtım artık desteklenmiyor` | `sku_code` eksik. `K katalog` → `--sku` |
| Panelde Deploy düğmesi pasif | Paket seçilmemiş; hiçbir paket ön seçili gelmez |
| `sold_out` / paket alınamıyor | Stok yok. Başka ALINABILIR paket seç ya da `K bekleme-listesi <sku>` |
| `Bu projenin depolama kotası yetersiz` / pod açıldı ama `/data` yok | Proje depolama kotası dolu (hata mesajı kullanılan/toplam GiB'i söyler); kullanılmayan volume'leri kullanıcıyla temizle ya da başka proje kullan |
| Pod sürekli yeniden başlıyor, `Completed` | İmajın uzun süren süreci yok → `--acik-tut` veya `--komut` |
| `pip install` / `apt` asılı kalıyor | İnternet kapalı → pod'u `--internet` ile yeniden aç |
| `Could not resolve namespace ... Bu projeye erişiminiz yok` | Yanlış proje id'si ya da zone; `K projeler`, `K zonlar` |
| `422 ... fields` | Alan adı/tipi yanlış. Alanlar `reference/api.md`'de; tahmin etme |
| `calistir` "yanıt vermedi" | İş pod'da sürüyor olabilir. Tekrar gönderme; `ps` ile bak, gerekirse `arkaplan` ile baştan başlat |
| kptnpods `401 Missing kaptan_subdomain / kaptan_token` | Bağlantı açılmamış, 8 saatlik çerez dolmuş ya da istemci çerez tutmuyor → `K erisim`; programlarda iki sorgu parametresini her istekte gönder |
| Giriş sonrası "siteye ulaşılamıyor", adres `...kaptan.isnet.net.tr` | Relay uygulamaya iç adresi iletiyor. Önce public/base URL'yi `https://kptnpods.isnet.net.tr` yap; kalırsa `K relay-duzelt --pod X --port P` ve kullanıcıya `X-relay` bağlantısını ver (`reference/relay-duzeltme.md`) |
| nginx `getpwnam("nginx") failed` / yönlendirmede `:port` / `host not found in upstream` | `reference/relay-duzeltme.md` → "Hata çıkarsa" |
| Sekmede başka bir pod'un uygulaması görünüyor | Aynı tarayıcıda ikinci pod'un bağlantısı açılmış (çerez ezildi) → ayrı profil/gizli pencere |
| Arayüz açılıyor, giriş 500 | Uygulama hatası (çoğunlukla veritabanı/migration); `K loglar`, içeriden aynı isteği dene |
| Uygulamaya relay ile ulaşılamıyor (502/504) | Uygulama `127.0.0.1` dinliyor; `0.0.0.0`'a bind et. Relay yalnızca HTTP/WS taşır, ham TCP taşımaz |
| Bir pod diğerinin adını çözemiyor | Hedef pod `ports` ile açılmamış; adres `<pod-adı>-svc:<port>` |
| LLM `content: null` / boş cevap | Qwen düşünmeye bütçe harcadı; `--dusun`'u kaldır ya da `--max` artır |
| LLM 429 | İstekleri paralel değil sıralı gönder |

Ayrıntılı sorun giderme: `reference/sorun-giderme.md`. Uç noktalar, relay ve pod'lar arası ağ: `reference/api.md`. Docker/compose/Kubernetes çevirisi: `reference/donusturme.md`. İç adrese yönlendirme ve nginx düzeltmesi: `reference/relay-duzeltme.md`. Panel şablonları: `reference/sablonlar.json` (`K sablonlar`).

Resmi doküman: https://kptndocs.isnet.net.tr/docs. Dokümandaki bazı örnekler eski: `POST /pods` örneğinde `sku_code` yok, zone örneği `tr-ist1` ama canlı zone `isnet-tr1`. Çelişkide canlı API'ye güven (`K zonlar`, `K katalog`).
