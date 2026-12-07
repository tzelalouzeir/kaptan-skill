# Değişiklikler

## 1.1.0 (2026-12-07)

- `kurulum`: etkileşimli giriş sihirbazı. Parola gizli sorulur, giriş denenir, bilgiler 600 izinle kaydedilir; varsayılan proje ve LLM anahtarı da sorulur.
- `doktor`: Python, giriş bilgisi, erişim, giriş, proje, bakiye ve stok kontrolü; her sorunun altında çözümü yazar.
- `cikis [--hepsi]`.
- Slash komutları: `/kaptan:kurulum`, `/kaptan:durum`.
- `install.sh`: `~/.local/bin/kaptan` kısayolu; Python sürümü kontrolü.
- Windows: çıktı pipe'a giderken UTF-8 (Türkçe karakterler çökmez).
- Başlangıç rehberi, SSS, issue şablonları, çevrimdışı testler ve CI (Linux/macOS/Windows, Python 3.9 ve 3.12).

## 1.0.0 (2026-12-07)

- İlk sürüm: SKU kontrollü pod açma, `calistir`/`arkaplan`/`izle`, dosya aktarımı, relay erişimi, volume'ler, Qwen LLM.
