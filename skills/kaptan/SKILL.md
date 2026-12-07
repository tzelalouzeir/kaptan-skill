---
name: kaptan
description: Use when working with Gao Kaptan (kaptan.isnet.net.tr, İşNet GPU bulutu) - opening/deploying a pod, choosing a SKU/paket, GPU or MIG (H200 1g.18gb, 1g.35gb, 4g.71gb), volumes, running commands or long jobs in a pod, moving files, exposing a port, or calling Kaptan's Qwen LLM API. Also when a Kaptan request fails - "Serbest kaynak (SKU'suz) dağıtım artık desteklenmiyor", Deploy düğmesi pasif, sold_out, 422 validation, 429 kilidi, /data yok, exec zaman aşımı, pod açılmıyor.
---

# Kaptan

Gao Kaptan, İşNet'in Kubernetes tabanlı GPU bulutudur. Pod açarsın, içinde komut çalıştırırsın, saatlik paket ücreti bakiyeden düşer. Bu skill, Kaptan'ı API üzerinden kullanmak için `scripts/kaptan.py` aracını ve sahada öğrenilmiş tuzakları verir.

**Temel kural:** Pod açmadan önce `katalog` çalıştır. SKU (paket) zorunludur ve stok değişir; hafızandan ya da dokümandan paket adı yazma.

## Araç

Bu skill yüklendiğinde gösterilen temel dizindeki `scripts/kaptan.py`. Yalnızca Python 3.9+ standart kütüphanesi gerekir. Aşağıda `K` = `python3 <skill-dizini>/scripts/kaptan.py`.

```bash
K doktor                     # kurulum/giriş/bakiye/stok kontrolü: Kaptan işinde ilk komut
K giris                      # bilgileri dener, token'ı önbelleğe alır (~/.cache/kaptan/)
K katalog                    # satın alınabilir paketler: SKU, vCPU, RAM, MIG, USD/saat
K projeler | podlar | volumeler | bakiye | zonlar
K pod-ac --ad egitim --sku h200-1g18 --imaj pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime \
         --acik-tut --internet --volume 20      # kuru deneme için --kuru
K durum --pod egitim
K calistir --pod egitim "nvidia-smi -L"         # kısa iş, en çok 300 sn (--sure)
K arkaplan --pod egitim train "cd /data/proje && python train.py"   # saatlerce sürebilir
K izle --pod egitim train                       # log sonu + [BİTTİ, çıkış kodu N] / [sürüyor]
K gonder --pod egitim proje.tgz /data/proje.tgz
K al --pod egitim /data/sonuc.tgz sonuc.tgz
K olaylar --pod egitim / loglar --pod egitim    # açılmayan pod'da ilk bakılacak yerler
K dis-erisim --pod web 8000 && K erisim --pod web   # relay URL'si 600 izinli dosyaya yazılır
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

## Para birimi

Kaptan'daki bütün fiyatlar ve bakiye **USD**'dir: `hourly_price`, `hourly_cost`, `credit_balance`, `estimated_hourly_cost`, LLM token fiyatları. Panel de `$` gösterir. Kullanıcıya tutarları `$1.19/saat` biçiminde söyle; TL'ye çevirme, ₺ yazma. TL karşılığı sorulursa güncel kuru bilmediğini söyle ve panelin Faturalandırma → Ödeme sayfasına bakmasını öner.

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
| Uygulama dışarıdan 401 | Relay token'ı gerekiyor → `K erisim` |
| Uygulamaya relay ile ulaşılamıyor | Uygulama `127.0.0.1` dinliyor; `0.0.0.0`'a bind et. Relay yalnızca HTTP/WS taşır, ham TCP taşımaz |
| LLM `content: null` / boş cevap | Qwen düşünmeye bütçe harcadı; `--dusun`'u kaldır ya da `--max` artır |
| LLM 429 | İstekleri paralel değil sıralı gönder |

Ayrıntılı sorun giderme: `reference/sorun-giderme.md`. Uç noktalar ve istek gövdeleri: `reference/api.md`.

Resmi doküman: https://kptndocs.isnet.net.tr/docs. Dokümandaki bazı örnekler eski: `POST /pods` örneğinde `sku_code` yok, zone örneği `tr-ist1` ama canlı zone `isnet-tr1`. Çelişkide canlı API'ye güven (`K zonlar`, `K katalog`).
