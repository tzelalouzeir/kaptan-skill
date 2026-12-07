# Kaptan API: doğrulanmış uç noktalar ve gövdeler

Taban: `https://kaptan.isnet.net.tr/api/v1`. Korumalı uçlar `Authorization: Bearer <access_token>` ister.
Cevaplar genellikle `{"success": true, "data": ...}` biçimindedir. Hatalar `{"error", "code", "fields", "ref"}` döner;
`fields`, hangi alanın neden reddedildiğini söyler.

Bu sayfadaki her şey canlı API'ye karşı denendi (Aralık 2026). Resmi referans: https://kptndocs.isnet.net.tr/docs/api.
Belgelenmemiş bir alan gerekiyorsa panelin kendi isteğine bak: tarayıcı geliştirici araçları → Network → panelde aynı işlemi yap.

## Kimlik

| İstek | Gövde | Not |
|---|---|---|
| `POST /auth/login` | `{"email_or_username", "password"}` | `data.access_token`, `data.refresh_token`, `data.expires_in` (sn). Tekrarlı denemeler 429 kilidine düşürür |
| `POST /auth/refresh` | `{"refresh_token"}` | Login yerine bunu kullan |
| `POST /auth/logout` | | |

## Keşif

| İstek | Ne verir |
|---|---|
| `GET /zones` | `data.zones[]`: `zone_id` (ör. `isnet-tr1`), `status`, `user_deployable`, `gpu_serving_mode`, `storage_classes` |
| `GET /skus/catalog[?zone_id=]` | **Paket listesi** (dokümanda yok). `data.skus[]`: `sku_code`, `family` (`cpu`/`mig`/…), `shape{vcpu, memory_gib, local_storage_gib, gpu_count, mig_profile}`, `hourly_price` (**USD**/saat), `sellable`, `blocked_reasons` (ör. `sold_out`), `stock{available,total}`. Ayrıca `data.default_infra_sku_code` |
| `POST /skus/waitlist` | `{"zone_id","sku_code","quantity":1}`: tükenmiş paket için bekleme listesi. `GET /skus/waitlist`, `DELETE /skus/waitlist/{id}` |
| `GET /projects` | Projeler (`id` = pod isteklerindeki `tenant_id`) |
| `POST /projects` | `{"name","zone_id"}` |
| `GET /tenants/my-tenant` | Varsayılan kişisel proje |
| `GET /billing/balance` | `credit_balance` (USD), `estimated_hourly_cost` (USD/saat), `is_low_balance` |
| `GET /pricing` | Bileşen birim fiyatları, `currency: USD`. Paket fiyatı = vCPU × çekirdek-saat + RAM GB × GB-saat + disk GB × GB-saat (+ GPU/MIG) |
| `GET /gpus/check-availability?gpu_type=mig&mig_profile=1g.18gb&zone_id=isnet-tr1` | Kapasite var mı |

## Pod oluşturma: `POST /pods`

Zorunlu: `tenant_id`, `name` (≥3 karakter, küçük harf/rakam/tire), `image`, `sku_code`. `zone_id` verilmeli.
SKU'suz istek: `400 Serbest kaynak (SKU'suz) dağıtım artık desteklenmiyor`. SKU verildiğinde `cpu_request`, `memory_limit`, `gpu_type` gibi alanlar gönderilmez; kaynaklar paketten gelir.

```json
{
  "tenant_id": "<proje-id>",
  "name": "egitim",
  "image": "pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime",
  "zone_id": "isnet-tr1",
  "sku_code": "h200-1g18",
  "command": ["sh", "-c", "sleep infinity"],
  "allow_internet_egress": true,
  "env": {"HF_HOME": "/data/hf"},
  "storage": {"size": "20Gi", "mount_path": "/data", "access_mode": "ReadWriteOnce", "volume_type": "persistent"}
}
```

İsteğe bağlı alanlar (panelin gönderdikleri):

| Alan | Anlamı |
|---|---|
| `command`, `args` | Dizi. Platform bunları kök hazırlık betiğinden sonra `exec` eder |
| `allow_internet_egress: true` | Dışarı çıkış (varsayılan kapalı). Şirket genelinde internet kapalıysa etkisizdir (`GET /companies/me` → `internet_access`) |
| `env` | `{"K": "V"}` |
| `env_group_ids` | Kayıtlı env grupları |
| `storage{size, mount_path, access_mode, volume_type, storage_class?}` | Pod'la birlikte `<ad>-storage` volume'ü oluşturur. **Proje kotası doluysa sessizce atlanır**; pod açıldıktan sonra `pvc_id` dolu mu bak |
| `pvc_id` + `mount_path` | Var olan volume'ü bağla. Çalışan pod'a sonradan volume eklenmez |
| `ports[{container_port, protocol, name}]`, `web_port` | Uygulama portu |
| `expose_ingress: true` | Relay ile dışarı aç |
| `run_as_user`, `run_as_group`, `files` | Gelişmiş |

Sorgu parametreleri: `?skip_security_scan=true`, `?allow_high_vulnerabilities=true`. Panel bunları imaj güvenlik taraması dağıtımı engellediğinde kullanır. Kullanıcı onayı olmadan kullanma.

Kabul edilmeyen eski alanlar: `auto_delete_hours`, `create_service`, `volume_mount_path` (yerine `mount_path`).

## Pod yaşam döngüsü

| İstek | Not |
|---|---|
| `GET /pods?tenant_id=` | `data` liste. Kayıtlar `ingress_auth_token` içerir: tümünü yazdırma |
| `GET /pods/{id}` | `status`, `phase`, `message`, `reason`, `pvc_id`, `ingress_host`, `restart_count`, `sleep_mode` |
| `GET /pods/{id}/events` | Kubernetes olayları (zamanlama, imaj çekme, OOM) |
| `GET /pods/{id}/logs?tail_lines=100[&previous=true]` | `data.logs` |
| `POST /pods/{id}/start` · `stop` · `restart` · `wakeup` · `extend-sleep` | |
| `POST /pods/{id}/sleep` | `{"wake_after_minutes": N}` isteğe bağlı. Faturalama durur, **konteyner diski silinir**, volume kalır |
| `PUT /pods/{id}` | Kaynak/paket değişikliği (ayrı resize ucu yok) |
| `DELETE /pods/{id}[?delete_pvc=true]` | `delete_pvc` olmadan volume kalır |

## Komut çalıştırma

| İstek | Gövde | Not |
|---|---|---|
| `POST /pods/{id}/exec` | `{"command": "...", "timeout": 1-300}` | Varsayılan 30 sn, üst sınır 300 (fazlası 422). `data.stdout/stderr/exit_code/duration_ms`. Dakikada 20 istek |
| `POST /pods/{id}/exec/job` | `{"command"}` | Sunucu tarafında iş; `data.job_id`. Yine 300 sn sınırlı |
| `GET /pods/{id}/exec/job/{job_id}` | | `status` (`running`/`succeeded`/…), `exit_code`, `stdout_tail`, `stderr_tail` |
| `GET /pods/{id}/exec/job/{job_id}/stream` | | SSE |
| `POST /pod-terminals/sessions` | `{"pod_id"}` | Tarayıcı terminali için WebSocket oturumu |

300 sn'yi aşan işler için pod içinde `setsid nohup sh -c '...' > log 2>&1 &` (aracın `arkaplan` komutu).

## Volume

| İstek | Gövde |
|---|---|
| `GET /pvcs?tenant_id=` | `id, name, size, status, volume_type, storage_class` |
| `POST /pvcs` | `{"tenant_id", "name", "size": "20Gi", "zone_id"}`. Kota aşımı: `400 Bu projenin depolama kotası yetersiz...` |
| `DELETE /pvcs/{id}` | |

Varsayılan depolama sınıfı `nfs-prod` (NFS); `df` gerçek kotayı değil, paylaşılan diski gösterir.

## Dış erişim (relay)

1. `POST /pods/{id}/expose` `{"web_port": 8000}` ya da pod'u `expose_ingress: true` + `web_port` ile aç. Uygulama `0.0.0.0`'a bind olmalı.
2. `POST /pods/{id}/access-token/regenerate` → `data.api_token`. (`GET .../access-token` yalnızca `has_token` döner; `POST .../access-token` 405.) Yeni token eskisini geçersiz kılar.
3. Bağlantı: `https://kptnpods.isnet.net.tr/<yol>?kaptan_subdomain=<ingress_host'un ilk etiketi>&kaptan_token=<api_token>`.

Relay'in davranışı (canlı denendi):

- İlk istek, `kptnpods.isnet.net.tr` alan adına `kaptan_subdomain` ve `kaptan_token` çerezlerini yazar (HttpOnly, 8 saat). Tarayıcı sonraki sayfalarda, yönlendirmelerde ve arayüzün kendi isteklerinde bu çerezleri gönderir. 8 saat sonra bağlantıyı yeniden aç.
- Çerezler alan adına bağlıdır, pod'a değil. **Aynı tarayıcıda ikinci bir pod'un bağlantısını açmak birincinin çerezini ezer**; açık sekmedeki ilk uygulama artık ikinci pod'a gider. Aynı anda iki pod'un arayüzü için ayrı tarayıcı profili ya da gizli pencere kullan.
- Uygulama, tarayıcının gördüğü adresi değil relay'in ilettiği iç adresi (`<pod>-<hash>.kaptan.isnet.net.tr`) görür. Bu iç adres dışarıdan çözülmez. Kendi adresini mutlak URL olarak üreten uygulamaların "public/base URL" ayarı `https://kptnpods.isnet.net.tr` olmalı (LiteLLM'de `PROXY_BASE_URL`). Web çatısının sonu `/`'siz adres yönlendirmeleri bu ayarı dinlemez; relay `Location` başlığını düzeltmediği için onlar `relay-duzelt` (nginx pod'u) ister: `relay-duzeltme.md`. Yol öneki yoktur; uygulama kökte (`/`) çalışır.
- Çerez tutmayan programlar (OpenAI SDK, curl) her istekte iki sorgu parametresini göndermeli. Örnek: `OpenAI(base_url="https://kptnpods.isnet.net.tr/v1", api_key="<uygulamanın anahtarı>", default_query={"kaptan_subdomain": "...", "kaptan_token": "..."})`. `Authorization` başlığı uygulamaya olduğu gibi iletilir; uygulamanın kendi anahtarı için kullanılabilir.
- Çerez ya da parametre yoksa cevap `401 {"error": "Missing kaptan_subdomain / kaptan_token. Open the pod's access link first."}`.
- Yalnızca HTTP/WebSocket ve pod başına tek port taşınır. Veritabanı gibi ham TCP servisleri dışarı açılamaz; aynı projedeki pod'lardan `<pod>-svc:<port>` ile kullanılır.

## Pod'lar arası ağ

`files` alanıyla verilen dosyalar pod'a bağlanmış (mount) gelir; çalışırken yerinde değiştirilemez (`Device or resource busy`). Kalıcı değişiklik pod'u yeniden açmayı gerektirir.

Aynı projedeki pod'lar birbirine `http://<pod-adı>-svc:<port>` (uzun hâli `<pod-adı>-svc.<namespace>.svc.cluster.local`) ile ulaşır. Servis yalnızca pod `ports` ile açıldıysa oluşur; `ports` vermeyen pod'un adı çözülmez. `namespace` `GET /pods/{id}` cevabında bulunur. İnternetsiz pod'dan Kaptan LLM'i: `http://inference-proxy.kaptan-inference.svc.cluster.local:8080/v1`.

## LLM (OpenAI uyumlu)

Taban `https://kaptan.isnet.net.tr/api/v1/inference/v1`, anahtar `Authorization: Bearer sk-...` (Panel → LLM Servisi → Anahtarlar). Uçlar: `/chat/completions`, `/completions`, `/embeddings`, `/rerank`, `/models`, `/usage`.

| Model | Kullanım |
|---|---|
| `Qwen/Qwen3.8-27B-FP8` | Zor akıl yürütme, araç kullanımı, görsel girdi (128K bağlam) |
| `Qwen/Qwen3.6-35B-A3B-FP8` | Hızlı işler: özet, sınıflandırma (~2 kat hızlı) |
| `Qwen/Qwen3-Embedding-4B` | Gömme |
| `Qwen/Qwen3-Reranker-0.6B` | Yeniden sıralama |

`"chat_template_kwargs": {"enable_thinking": false}` önerilir; açıkken `content: null` dönebilir. İstekleri sıralı gönder. İnterneti kapalı pod içinden: `http://inference-proxy.kaptan-inference.svc.cluster.local:8080/v1/chat/completions` (aynı anahtar).

OpenAI SDK örneği:

```python
from openai import OpenAI
c = OpenAI(base_url="https://kaptan.isnet.net.tr/api/v1/inference/v1", api_key=os.environ["KAPTAN_API_KEY"])
r = c.chat.completions.create(model="Qwen/Qwen3.6-35B-A3B-FP8", messages=[{"role": "user", "content": "Selam"}],
                              max_tokens=512, extra_body={"chat_template_kwargs": {"enable_thinking": False}})
```
