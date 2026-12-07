# Baştan sona başlangıç

Hiç Kaptan kullanmamış biri için: hesap açmaktan Claude Code'la ilk GPU işini çalıştırmaya kadar. Toplam 10-15 dakika.

- [1. Gerekenler](#1-gerekenler)
- [2. Kaptan hesabı](#2-kaptan-hesabı)
- [3. Skill'i Claude Code'a kur](#3-skilli-claude-codea-kur)
- [4. Giriş bilgilerini gir](#4-giriş-bilgilerini-gir)
- [5. Kontrol et](#5-kontrol-et)
- [6. İlk pod](#6-ilk-pod)
- [7. Parayı boşa harcamamak](#7-parayı-boşa-harcamamak)
- [8. Güncelleme ve kaldırma](#8-güncelleme-ve-kaldırma)

## 1. Gerekenler

| | |
|---|---|
| Claude Code | https://claude.com/claude-code (terminal, masaüstü uygulaması ya da VS Code eklentisi) |
| Python 3.9+ | macOS/Linux'ta çoğunlukla hazırdır: `python3 --version`. Windows: https://www.python.org/downloads/ (kurarken "Add to PATH" kutusunu işaretle), sonra `py --version` |
| Kaptan hesabı | Aşağıda |

Ek bir Python paketi gerekmez; araç yalnızca standart kütüphaneyle çalışır.

## 2. Kaptan hesabı

1. https://kaptan.isnet.net.tr adresinde kayıt ol (e-posta + parola).
2. Gelen e-postadaki bağlantıyla adresini doğrula. Doğrulanmamış hesap giriş yapamaz.
3. Doğrulanan hesaba küçük bir **hoş geldin bakiyesi** tanımlanır. CPU paketleriyle denemeye yeter; GPU paketleri saatte 1-5 USD civarındadır. Fiyatlar ve bakiye **USD** cinsindendir.
4. Bakiye yüklemek istersen: Panel → Faturalandırma → Ödeme (havale/EFT ya da kart). Bunun için profilde firma bilgileri ve KYB doğrulaması istenir. Deneme için gerekmez.
5. İsteğe bağlı, LLM (Qwen) kullanacaksan: Panel → **LLM Servisi** → **Anahtarlar** → yeni anahtar. `sk-...` ile başlayan anahtarı bir kenara not et.

Şirket hesabındaysan pod açabilmen için şirket sahibinin seni ilgili projeye eklemesi gerekir.

## 3. Skill'i Claude Code'a kur

### A. Eklenti olarak (önerilen, her işletim sisteminde)

Claude Code oturumunun içinde:

```
/plugin marketplace add tzelalouzeir/kaptan-skill
/plugin install kaptan@kaptan-skill
```

Ya da normal terminalden:

```bash
claude plugin marketplace add tzelalouzeir/kaptan-skill
claude plugin install kaptan@kaptan-skill
```

Kurduktan sonra Claude Code'u kapatıp yeniden aç.

### B. Elle (macOS / Linux / WSL)

```bash
git clone https://github.com/tzelalouzeir/kaptan-skill.git
cd kaptan-skill
sh install.sh
```

Bu yol ayrıca `~/.local/bin/kaptan` kısayolunu kurar; terminalde doğrudan `kaptan katalog` yazabilirsin. Skill'i yalnızca bir projeye kurmak için o projenin klasöründe `sh /yol/kaptan-skill/install.sh --proje` çalıştır.

## 4. Giriş bilgilerini gir

Parolanı **Claude'a sohbette yazma.** Kurulum sihirbazını kendi terminalinde çalıştır. Sihirbaz parolayı ekranda göstermeden sorar, girişi dener ve bilgileri yalnızca senin bilgisayarındaki `~/.config/kaptan/kaptan.env` dosyasına, sadece senin okuyabileceğin izinle (600) yazar.

En kolayı: Claude Code'da `/kaptan:kurulum` yaz. Claude kontrolü yapar ve çalıştırman gereken komutu tam yoluyla verir. Komutu **ayrı bir terminal penceresinde** çalıştır.

Ya da doğrudan:

| Kurulum yolu | Komut |
|---|---|
| Elle kurulum (B) | `kaptan kurulum` |
| Eklenti, macOS/Linux | `python3 "$(ls -d ~/.claude/plugins/cache/kaptan-skill/kaptan/*/skills/kaptan/scripts/kaptan.py \| tail -1)" kurulum` |
| Eklenti, Windows PowerShell | `py (Get-ChildItem "$HOME\.claude\plugins\cache\kaptan-skill\kaptan\*\skills\kaptan\scripts\kaptan.py" \| Select-Object -Last 1).FullName kurulum` |

Sihirbaz sırayla şunları sorar:

```
Kullanıcı adı veya e-posta []: ali@ornek.com
Parola (yazarken görünmez; boş = eskisini koru):
Giriş deneniyor...
Giriş tamam, bilgiler kaydedildi.

Projelerin:
  1. kisisel
  2. ekip-projesi
Varsayılan proje numarası (boş = her seferinde sor): 1

LLM API anahtarı (sk-..., boş = atla):
```

Elle yazmak istersen dosya biçimi şu (izni `chmod 600` yap):

```
KAPTAN_USERNAME=ali@ornek.com
KAPTAN_PASSWORD=parolan
KAPTAN_PROJE=kisisel
KAPTAN_API_KEY=sk-...
```

Aynı anahtarlar ortam değişkeni ya da çalışma klasöründeki `.env` dosyası olarak da verilebilir (öncelik: ortam > `.env` > `~/.config/kaptan/kaptan.env`). `.env`'i `.gitignore`'a eklemeyi unutma.

## 5. Kontrol et

Claude Code'a "Kaptan kurulumumu kontrol et" de ya da terminalde `kaptan doktor` çalıştır:

```
✔ Python 3.12.3
✔ Giriş bilgisi: /home/ali/.config/kaptan/kaptan.env
✔ /home/ali/.config/kaptan/kaptan.env izni 600
✔ Kaptan'a erişim (https://kaptan.isnet.net.tr/api/v1)
✔ Giriş
✔ Projeler: ['kisisel']
✔ Bakiye: $42.5 (USD)
✔ Şu an alınabilir paketler: ['cpu.std-1', 'h200-1g35']
· LLM API anahtarı yok (yalnızca `llm` için gerekli)

Her şey yolunda.
```

✘ olan satırın altında ne yapılacağı yazar. Sık sorunlar: [SSS](SSS.md).

## 6. İlk pod

Claude Code'a doğal dille söyle:

> Kaptan'da en ucuz CPU paketiyle "deneme" adlı bir pod aç, içinde python sürümünü yazdır, sonra pod'u sil.

> Kaptan'da GPU'lu bir pod aç (alınabilir en küçük MIG), internet ve 20 GB kalıcı disk olsun. Bu klasörü oraya kopyala, `pip install -r requirements.txt` ve `python train.py`'yi arka planda başlat.

Claude önce `katalog`'a bakar ve şu an stokta olan paketleri ve saatlik ücretlerini söyler. Pahalı paket açmadan önce onay ister.

Panelin Katalog'undaki hazır şablonlar da kullanılabilir: "Kaptan'da Jupyter şablonunu aç" ya da terminalde `kaptan sablonlar`. Elinde bir `docker-compose.yml` ya da `docker run` komutu varsa Claude'a ver; Kaptan'a çevirir.

### Panelden açmak istersen

1. Sol menüden projeyi seç.
2. **Katalog** → bir şablon (ör. Jupyter) ya da **Pod Dağıtımı** (`/pods/new`).
3. **Kaynak** adımında bir **paket (SKU) kartına tıkla.** Hiçbir paket ön seçili gelmez ve paket seçilmeden **Deploy düğmesi gri kalır.** "Deploy olmuyor" şikâyetlerinin çoğu buradan çıkar. Soluk kartlar tükenmiş paketlerdir.
4. Kalıcı veri gerekiyorsa Gelişmiş → volume boyutu. pip/apt gerekiyorsa internet erişimini aç.
5. Deploy → Podlarım → Terminal sekmesi.

## 7. Parayı boşa harcamamak

- Ücret, pod **çalıştığı sürece** saatlik paket fiyatı kadar düşer; GPU'yu kullanmasan da işler.
- İş bitince: `uyut` (ücret durur, kalıcı disk kalır, konteyner diski silinir) ya da `sil`.
- Claude'a ara sıra "Kaptan'da neler açık, saatte ne harcıyorum?" diye sor ya da `/kaptan:durum` kullan. Eklenti ayrıca her oturumun başında çalışan pod'ları hatırlatır.
- Uzun bir işi başlatırken "bitince pod'u uyut" de: Claude işi takip eder ve bitince pod'u uyutur (bilgisayarın açık kalmalı).
- Pod açarken bakiye 24 saatten az yetecekse Claude bunu söyler.
- Bakiye sıfırlanınca pod'lar askıya alınır; bakiye yüklenince geri gelir.

## 8. Güncelleme ve kaldırma

| | Eklenti | Elle |
|---|---|---|
| Güncelle | `/plugin marketplace update kaptan-skill` sonra `/plugin update kaptan@kaptan-skill` | `git pull && sh install.sh` |
| Kaldır | `/plugin uninstall kaptan@kaptan-skill` | `rm -rf ~/.claude/skills/kaptan ~/.local/bin/kaptan` |

Kayıtlı giriş bilgilerini ve token'ı silmek için: `kaptan cikis --hepsi` (ya da `rm -rf ~/.config/kaptan ~/.cache/kaptan`).
