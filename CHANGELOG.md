# Değişiklikler

## 1.1.1 (2026-12-07)

- **Düzeltme: para birimi.** Kaptan fiyatları ve bakiyesi USD'dir (`/pricing` → `currency: USD`, panel `$` gösterir); skill ve araç yanlışlıkla ₺ gösteriyordu. `katalog` artık `USD/saat` ve `$` basar; `bakiye`, `podlar`, `pod-ac` çıktılarındaki alanlar `_usd` ile biter. SKILL.md'ye Claude'un tutarları TL'ye çevirmemesi kuralı eklendi.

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
