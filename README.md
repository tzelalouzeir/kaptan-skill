# Kaptan Skill: Claude Code ile Gao Kaptan GPU bulutu

[Gao Kaptan](https://kaptan.isnet.net.tr) (İşNet) üzerinde pod açmayı, GPU/MIG paketi seçmeyi, uzun eğitim işlerini, dosya aktarımını ve Qwen LLM API'sini Claude Code'a öğreten bir skill. Yanında yalnızca Python standart kütüphanesiyle çalışan bir CLI (`kaptan.py`) gelir.

Gerçek bir tez projesinde aylarca Kaptan kullanılırken çıkan sorunlar ve çözümleri bu skill'de toplandı. Kullanıcıların en sık takıldığı noktalar:

- **Deploy olmuyor, SKU bulunamıyor.** Kaptan artık yalnızca paket (SKU) ile dağıtım kabul ediyor. Paket listesi uç noktası (`/skus/catalog`) dokümanda yok, dokümandaki pod örneğinde de SKU yok. Skill önce kataloğa bakar ve yalnızca stokta olan paketi seçer.
- **Paket tükenmiş (`sold_out`).** Alternatif paket önerir ya da bekleme listesine yazar.
- **Volume sessizce bağlanmıyor.** Proje depolama kotası doluyken pod açılıyor ama `/data` gelmiyor. Araç bunu yakalar ve uyarır.
- **Uzun iş yarıda kalıyor ya da iki kez çalışıyor.** `exec` en çok 300 sn bekler ve idempotent değildir. Uzun işler arka planda, log'a yazılarak başlatılır.
- **Login kilidi (429).** Token önbelleğe alınır ve yenilenir; her komutta login yapılmaz.

## Kurulum

### Yol 1: Claude Code eklentisi (önerilen)

Claude Code içinde:

```
/plugin marketplace add tzelalouzeir/kaptan-skill
/plugin install kaptan@kaptan-skill
```

Kurulumdan sonra Claude Code'u yeniden başlat. Güncellemek için: `/plugin marketplace update kaptan-skill`.

### Yol 2: Elle kopyalama

```bash
git clone https://github.com/tzelalouzeir/kaptan-skill.git
cd kaptan-skill
sh install.sh            # ~/.claude/skills/kaptan (tüm projeler)
# ya da kendi projenin klasöründe:
sh /yol/kaptan-skill/install.sh --proje   # ./.claude/skills/kaptan
```

`install.sh` skill'i kopyalar ve yoksa `~/.config/kaptan/kaptan.env` şablonunu oluşturur.

### Giriş bilgileri

`~/.config/kaptan/kaptan.env` (izin `600`; parolayı Claude'a sohbette yazma):

```
KAPTAN_USERNAME=kullanici_adi_veya_eposta
KAPTAN_PASSWORD=parolan
KAPTAN_API_KEY=sk-...      # yalnızca LLM için: Panel → LLM Servisi → Anahtarlar
KAPTAN_PROJE=              # isteğe bağlı: birden çok projen varsa varsayılan
```

Aynı anahtarlar ortam değişkeni olarak ya da çalışma klasöründeki `.env` dosyasında da verilebilir. `.env`'in `.gitignore`'da olduğundan emin ol.

Hesabın yoksa: kaptan.isnet.net.tr'de kayıt ol, e-postanı doğrula. Hoş geldin bakiyesi ilk denemeler için yeter. Bakiye yüklemek için firma/KYB bilgisi istenir.

## Kullanım

Claude Code'a doğal dille söyle:

> Kaptan'da 1g.18gb MIG'li bir pod aç, internet ve 20 GB kalıcı disk olsun, içine bu repoyu kopyalayıp `train.py`'yi arka planda başlat.

> Kaptan'daki egitim pod'unda iş bitti mi, son logları göster.

> Kaptan'da hangi paketler şu an alınabilir, saatlik ne kadar?

Skill kendiliğinden devreye girer. İstersen `/kaptan` ile de çağırabilirsin.

CLI'ı doğrudan da kullanabilirsin (`K = python3 ~/.claude/skills/kaptan/scripts/kaptan.py`):

```bash
K giris
K katalog
K pod-ac --ad egitim --sku h200-1g18 --imaj pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime --acik-tut --internet --volume 20
K gonder --pod egitim proje.tgz /data/proje.tgz
K calistir --pod egitim "cd /data && tar xzf proje.tgz && nvidia-smi -L"
K arkaplan --pod egitim train "cd /data/proje && pip install -r requirements.txt && python train.py"
K izle --pod egitim train
K al --pod egitim /data/proje/sonuc.tgz sonuc.tgz
K uyut --pod egitim        # faturalama durur, volume kalır
K sil --pod egitim --evet  # volume kalır; --volume-de ile o da silinir
```

Tüm komutlar: `K --help`, `K pod-ac --help`.

## İçerik

```
skills/kaptan/
  SKILL.md                    Claude'un okuduğu ana rehber: akış, kurallar, hata tablosu
  scripts/kaptan.py           CLI (Python 3.9+, bağımlılık yok)
  reference/api.md            Canlı API'ye karşı doğrulanmış uç noktalar ve istek gövdeleri
  reference/sorun-giderme.md  Belirti → sebep → çözüm
.claude-plugin/               Claude Code eklenti ve marketplace bildirimleri
install.sh                    Elle kurulum
```

## Güvenlik

- Araç, API cevaplarındaki token ve parola alanlarını maskeler; pod kayıtlarının tamamını hiçbir zaman yazdırmaz.
- Token önbelleği `~/.cache/kaptan/token.json` (600). Relay erişim URL'leri `~/.config/kaptan/erisim-<pod>.url` (600) dosyasına yazılır, ekrana basılmaz.
- Skill, silme, uyutma ve pahalı GPU paketi açma gibi işlemlerden önce Claude'un sana sormasını ister.

## Uyarı

Bu proje topluluk tarafından hazırlanmıştır; İşNet'in resmî ürünü değildir. Kaptan API'si değişebilir. Bilgiler Aralık 2026'da canlı API'ye karşı doğrulandı (platform v0.92). Çelişki görürsen issue aç; resmî doküman: https://kptndocs.isnet.net.tr/docs.

## Lisans

MIT
