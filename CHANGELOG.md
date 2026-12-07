# Değişiklikler

## 1.3.0 (2026-12-08)

- **`relay-duzelt`:** Uygulama girişten sonra ya da bir menüde tarayıcıyı iç adrese (`<pod>-<hash>.kaptan.isnet.net.tr`) gönderiyorsa önüne bir nginx pod'u açar; iç adrese giden yönlendirmeleri göreli yapar. Her imajda çalışır. Taklit uygulamada ve LiteLLM'de canlı denendi.
- **`sablon-ac --relay-duzelt`:** Şablonla birlikte nginx pod'unu da açar.
- **`reference/relay-duzeltme.md`:** Belirti, sebep (relay `Host`'u iç adresle değiştirir; base URL ayarı web çatısının sonu `/`'siz yönlendirmelerini düzeltmez), teşhis komutları, iki çözüm ve "hata çıkarsa" tablosu (`getpwnam("nginx")`, `:port`'lu yönlendirme, `host not found in upstream`, mount edilmiş `files`, dönmeyen `calistir`, imajda olmayan `nc`).
- LiteLLM tarifi güncellendi: Postgres + LiteLLM + `relay-duzelt`; bekleme döngüsü Python soketiyle.
- README başlığı: `assets/banner.svg`.

## 1.2.0 (2026-12-08)

- **Kaptan'ı anlamak:** SKILL.md'ye pod modeli, pod'lar arası ağ ve relay'in nasıl çalıştığı; yeni bir şey kurarken izlenecek yol; "bir şey çalışmıyorsa katman katman teşhis" eklendi.
- **docker run / compose / Kubernetes çevirisi:** `reference/donusturme.md`. Canlı denenmiş LiteLLM + Postgres örneği dahil.
- **Relay, canlı testle belgelendi:** ilk bağlantı 8 saatlik çerez yazar; aynı tarayıcıda ikinci pod'un bağlantısı birincininkini ezer; mutlak URL üreten uygulamalara `https://kptnpods.isnet.net.tr` base URL'si verilmeli; programlar iki sorgu parametresini her istekte gönderir.
- **Pod'lar arası ağ:** `<pod-adı>-svc:<port>`; servis yalnızca `ports` verildiyse oluşur.
- **Panel şablonları:** `sablonlar` (arama, kategori, tam tanım) ve `sablon-ac` (panelin gönderdiği isteğin aynısı, üretilen parolalar 600 izinli dosyada). 65 şablonun 32'si canlı açılıp portu doğrulandı; sonuçlar ve notlar `reference/sablonlar.json`'da.
- **Para koruması:** `pod-ac` bakiyenin kaç saat yeteceğini verir, 24 saatten azsa `UYARI_BAKIYE`; `bakiye` → `kac_saat_yeter`; `izle --bitince-uyut` iş bitince pod'u uyutur; oturum başında çalışan pod'lar ve saatlik harcama hatırlatılır (`hatirlat`, SessionStart hook'u; parolayla giriş yapmaz, `KAPTAN_HATIRLATMA=0` kapatır).
- `pod-ac --arg`: imajın ENTRYPOINT'ine argüman (`docker run IMAJ arg...`).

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
