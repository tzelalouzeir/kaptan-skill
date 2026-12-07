<div align="center">

<img src="assets/banner.svg" alt="kaptan-skill" width="760">

**Claude Code ile Gao Kaptan GPU bulutunu konuşarak kullan.**

[![test](https://github.com/tzelalouzeir/kaptan-skill/actions/workflows/test.yml/badge.svg)](https://github.com/tzelalouzeir/kaptan-skill/actions/workflows/test.yml)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![Bağımlılık](https://img.shields.io/badge/bağımlılık-yok-brightgreen)
![Lisans](https://img.shields.io/badge/lisans-MIT-green)

[Başlangıç rehberi](docs/BASLANGIC.md) · [SSS](docs/SSS.md) · [API notları](skills/kaptan/reference/api.md) · [Sorun giderme](skills/kaptan/reference/sorun-giderme.md)

</div>

---

> Kaptan'da alınabilir en küçük GPU paketiyle bir pod aç, internet ve 20 GB kalıcı disk olsun. Bu repoyu oraya kopyala ve `train.py`'yi arka planda başlat. Bitince sonuçları indir.

Bu skill, [Gao Kaptan](https://kaptan.isnet.net.tr) (İşNet) üzerinde böyle bir isteği Claude Code'un baştan sona doğru yapabilmesi için gereken her şeyi içerir: hangi paketin (SKU) şu an alınabilir olduğu, pod'un nasıl açılacağı, saatler süren işin nasıl başlatılıp izleneceği, dosyaların nasıl taşınacağı ve sahada karşılaşılan tuzaklar.

## Neden?

Kaptan'ı API ya da Claude üzerinden kullananların sık takıldığı noktalar:

| Sorun | Bu skill ne yapıyor |
|---|---|
| **Deploy olmuyor.** `Serbest kaynak (SKU'suz) dağıtım artık desteklenmiyor` hatası ya da panelde gri Deploy düğmesi | SKU zorunlu, ama paket listesi uç noktası belgelerde yok. Skill önce kataloğa bakar ve yalnızca stoktaki paketi seçer |
| Paket tükenmiş (`sold_out`) | Alternatif önerir ya da bekleme listesine yazar |
| Pod açıldı ama `/data` yok | Proje kotası doluyken volume sessizce atlanıyor. Araç bunu yakalar ve uyarır |
| Uzun iş yarıda kalıyor ya da iki kez çalışıyor | Komut API'si en çok 300 sn bekler ve tekrar gönderilince işi ikinci kez başlatır. Uzun işler arka planda, log'lu başlar |
| Hesap 429 kilidine düşüyor | Token önbelleğe alınır ve yenilenir; her komutta giriş yapılmaz |
| Arayüz dışarıdan açılmıyor, giriş sonrası "siteye ulaşılamıyor", sekmede başka pod'un uygulaması | Relay'in nasıl çalıştığı canlı testle belgelendi (çerez, iç adres, base URL); Claude önce sorunun hangi katmanda olduğunu kanıtlar, gerekiyorsa `relay-duzelt` ile önüne doğru yapılandırılmış bir nginx pod'u koyar |
| Elinde `docker run`, `docker-compose.yml` ya da Kubernetes YAML var | Her konteyneri pod'a çevirme tablosu; pod'lar `<ad>-svc:<port>` ile konuşur |
| Panel kataloğundaki şablon ne istiyor, çalışıyor mu? | 65 şablonun tanımı ve test sonucu; `sablon-ac` paneldekiyle aynı isteği atar |
| GPU pod'u açık unutuldu | Pod açarken bakiye uyarısı, iş bitince otomatik uyutma, oturum başında hatırlatma |
| Dokümandaki örnekler eski (`tr-ist1` zone, SKU'suz pod) | Bilgiler canlı API'ye karşı test edildi |

## Kurulum: 3 adım

**1. Kaptan hesabı.** https://kaptan.isnet.net.tr adresinde kayıt ol ve e-postanı doğrula. Hoş geldin bakiyesi denemeye yeter.

**2. Skill'i kur.** Claude Code oturumunda:

```
/plugin marketplace add tzelalouzeir/kaptan-skill
/plugin install kaptan@kaptan-skill
```

Claude Code'u yeniden başlat. (Eklentisiz kurulum: `git clone` + `sh install.sh`, bkz. [rehber](docs/BASLANGIC.md#b-elle-macos--linux--wsl).)

**3. Giriş yap.** Claude Code'da şunu yaz:

```
/kaptan:kurulum
```

Claude kontrolü yapar ve ayrı bir terminalde çalıştırman gereken komutu verir. Sihirbaz parolayı ekranda göstermeden sorar, girişi dener ve bilgileri yalnızca bilgisayarındaki `~/.config/kaptan/kaptan.env` dosyasına (izin 600) yazar. **Parolanı Claude'a sohbette yazma.**

```
$ kaptan kurulum
Kullanıcı adı veya e-posta []: ali@ornek.com
Parola (yazarken görünmez; boş = eskisini koru):
Giriş deneniyor...
Giriş tamam, bilgiler kaydedildi.
```

Sonra `kaptan doktor` her şeyi ✔/✘ olarak kontrol eder. Ayrıntılı adımlar ve Windows komutları: **[docs/BASLANGIC.md](docs/BASLANGIC.md)**.

## Kullanım

Claude Code'a doğal dille söyle; skill kendiliğinden devreye girer:

- *"Kaptan'da şu an hangi paketler alınabilir, saatlik ne kadar?"*
- *"egitim pod'undaki iş bitti mi, son 50 satır logu göster."*
- *"Sonuç klasörünü sıkıştırıp bilgisayarıma indir, sonra pod'u uyut."*
- *"8000 portundaki uygulamayı dışarıya aç."*
- *"Kaptan'daki Qwen'e bu metni özetlet."*
- *"Şu docker-compose.yml'ı Kaptan'da ayağa kaldır."*
- *"LiteLLM arayüzü açılıyor ama girişten sonra siteye ulaşılamıyor, neden?"*
- *"Eğitim bitince pod'u uyut."*

Slash komutları: `/kaptan:kurulum` (giriş ve kontrol), `/kaptan:durum` (açık pod'lar, harcama, stok).

### Komut satırı

Skill'in kullandığı `kaptan.py`'yi doğrudan da kullanabilirsin (elle kurulumda kısayolu `kaptan`):

```bash
kaptan katalog
kaptan pod-ac --ad egitim --sku h200-1g18 --imaj pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime \
              --acik-tut --internet --volume 20
kaptan gonder --pod egitim proje.tgz /data/proje.tgz
kaptan arkaplan --pod egitim train "cd /data && tar xzf proje.tgz && python train.py"
kaptan izle --pod egitim train --bitince-uyut   # bitince pod'u uyutur, ücret durur
kaptan al --pod egitim /data/sonuc.tgz sonuc.tgz

kaptan sablonlar --ara jupyter                    # panel şablonları ve test sonuçları
kaptan sablon-ac jupyter --ad defter
```

<details>
<summary>Tüm komutlar</summary>

| Komut | Ne yapar |
|---|---|
| `kurulum` | Giriş bilgileri sihirbazı (parola gizli) |
| `doktor` | Python, bilgiler, erişim, giriş, proje, bakiye, stok kontrolü |
| `giris` / `cikis [--hepsi]` | Token'ı yenile / sil |
| `katalog [--hepsi]` | Paketler: vCPU, RAM, disk, MIG, USD/saat, stok |
| `bekleme-listesi SKU` | Tükenmiş paket için sıraya gir |
| `projeler`, `proje-ac AD` | Projeler |
| `bakiye`, `zonlar` | Bakiye, saatlik harcama, kaç saat yeteceği; zone listesi |
| `hatirlat` | Çalışan pod'lar ve harcama, tek satır (oturum başı hook'u) |
| `podlar`, `durum` | Pod listesi; tek pod'un durumu |
| `pod-ac` | Yeni pod (SKU ve stok kontrolü, bakiye uyarısı, volume doğrulaması, `--arg`, `--kuru` ile deneme) |
| `sablonlar [--ara X] [--goster SLUG]`, `sablon-ac SLUG --ad X` | Panel şablonları ve test sonuçları; şablondan pod |
| `calistir "komut" [--sure N]` | Kısa komut (en çok 300 sn), çıkış kodunu döndürür |
| `arkaplan ISIM "komut"` / `izle ISIM [--bitince-uyut]` | Saatler süren işi başlat / log sonu, bitip bitmediği; bitince uyut |
| `gonder` / `al` | Dosya yükle / indir (boyut doğrulamalı) |
| `loglar`, `olaylar` | Konteyner logları; Kubernetes olayları |
| `baslat`, `durdur`, `yeniden-baslat`, `uyut`, `uyandir` | Yaşam döngüsü |
| `dis-erisim PORT`, `erisim` | Relay ile dışarı aç; erişim URL'sini 600 izinli dosyaya yaz |
| `relay-duzelt --port P` | Uygulama girişten sonra iç adrese yönlendiriyorsa önüne nginx pod'u |
| `sil --evet [--volume-de]` | Pod'u (ve istenirse volume'ü) sil |
| `volumeler`, `volume-ac`, `volume-sil` | Kalıcı diskler |
| `llm "metin"`, `modeller` | OpenAI uyumlu Qwen çağrısı |

</details>

## Güvenlik

- Parola yalnızca kendi terminalindeki sihirbaza girilir. Skill, Claude'a parolayı sohbette istememesini söyler.
- Bilgiler, token önbelleği ve erişim URL'leri yalnızca senin okuyabileceğin dosyalarda (600) tutulur ve yalnızca kaptan.isnet.net.tr'ye gönderilir.
- API cevaplarındaki token ve parola alanları ekrana basılmadan maskelenir.
- Silme, uyutma ve pahalı GPU paketi açma gibi işlemlerden önce Claude onay ister.

## Proje yapısı

```
skills/kaptan/
  SKILL.md                    Claude'un okuduğu rehber: akış, kurallar, hata tablosu
  scripts/kaptan.py           CLI (Python 3.9+, bağımlılık yok)
  reference/api.md            Canlı API'ye karşı doğrulanmış uç noktalar, relay, pod'lar arası ağ
  reference/donusturme.md     docker run / compose / Kubernetes YAML → Kaptan
  reference/sablonlar.json    Panel şablonları + canlı test sonuçları
  reference/relay-duzeltme.md İç adrese yönlendirme: teşhis, nginx çözümü, hata tablosu
  reference/sorun-giderme.md  Belirti → sebep → çözüm (arayüz teşhis sırası dahil)
commands/                     /kaptan:kurulum, /kaptan:durum
hooks/hooks.json              Oturum başı hatırlatması (çalışan pod ve harcama)
docs/                         Başlangıç rehberi ve SSS
tests/                        Çevrimdışı testler (API taklit edilir)
.claude-plugin/               Claude Code eklenti ve marketplace bildirimleri
install.sh                    Eklentisiz kurulum + `kaptan` kısayolu
```

## Katkı

Hata ya da eski bilgi bulursan [issue aç](https://github.com/tzelalouzeir/kaptan-skill/issues/new/choose); Kaptan hata mesajındaki `ref` kodunu ekle, parola/token ekleme. Testler: `python3 -m unittest discover -s tests -v`.

## Uyarı

Topluluk projesidir; İşNet'in resmî ürünü değildir. Kaptan API'si değişebilir. Bilgiler Aralık 2026'da canlı API'ye karşı doğrulandı (platform v0.92). Resmî doküman: https://kptndocs.isnet.net.tr/docs.

## Lisans

[MIT](LICENSE)
