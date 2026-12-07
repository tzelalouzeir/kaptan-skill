# docker run / docker compose / Kubernetes YAML → Kaptan

Kaptan'da her şey **pod**'dur: tek konteyner, bir SKU, en çok bir volume. Docker ya da Kubernetes tanımını çevirirken her konteyneri bir pod'a eşle, sonra aşağıdaki tablolarla alanları taşı. Bilinen bir uygulamaysa önce `K sablonlar --ara <ad>` ile panelin şablonuna bak: imaj etiketi, port, env ve volume yolu orada hazırdır (`K sablonlar --goster <slug>`).

## Pod modeli: bilmen gerekenler

| Konu | Kaptan'da |
|---|---|
| Kaynak (CPU/RAM/GPU) | Yalnızca SKU belirler. `cpu.std-1` 1 vCPU/1 GiB, `cpu.std-2` 2 vCPU/4 GiB; daha fazla bellek isteyen uygulama ancak GPU paketlerine sığar. 4 GiB'tan fazla RAM isteyen bir compose servisini CPU paketine koyarsan OOMKilled olur |
| GPU | `--gpus all` ↔ MIG paketi. Pod tek bir MIG dilimi görür; çok GPU'lu (tensor parallel) kurulumlar yalnızca tam GPU paketi varsa |
| Kalıcı disk | Pod başına **bir** volume, tek bağlama yolu. Birden fazla `-v` varsa hepsini aynı volume'ün alt klasörlerine yönlendir (uygulamanın yol ayarlarıyla ya da komutta `ln -s`) |
| Konteyner diski | Yeniden başlatma, uyutma ve durdurmada silinir |
| Ağdaki adı | Aynı projedeki pod'lar birbirine `<pod-adı>-svc:<port>` ile ulaşır (uzun hâli `<pod-adı>-svc.<namespace>.svc.cluster.local`). **Servis yalnızca `ports` verildiyse oluşur**; port vermeyen pod'a başka pod ulaşamaz |
| Dışarı açma | Yalnızca HTTP/WebSocket, pod başına bir port (`web_port`), relay üzerinden: `https://kptnpods.isnet.net.tr/`. Ham TCP (Postgres, Redis) dışarı açılmaz |
| İnternet çıkışı | Varsayılan kapalı; `allow_internet_egress: true`. Sonradan açılmaz |
| Kök hazırlığı | Platform komuttan önce `apt-get install sudo curl` dener. İnternetsiz Debian/Ubuntu imajında bu birkaç dakika bekletir |
| İmaj derleme | Kaptan imaj derlemez. `build:` varsa imajı bir registry'ye (Docker Hub, GHCR) gönder ya da hazır bir taban imajda kurulumu komutla yap (şablonlardaki `pip install ...; exec gunicorn ...` gibi) |
| Dosya bağlama | Tek bir yapılandırma dosyası (`-v ./nginx.conf:/etc/nginx/nginx.conf`) için `files: [{"path": "/etc/nginx/nginx.conf", "content": "..."}]` alanı. Panelin trino ve laya şablonları bunu kullanır |
| Docker soketi, `privileged`, `network_mode: host`, `cap_add`, `devices` | API'de karşılığı yok. Docker-in-Docker gerektiren kurulumlar Kaptan'da çalışmaz |

## docker run

| docker run | `kaptan.py pod-ac` / `POST /pods` |
|---|---|
| `IMAGE` | `--imaj IMAGE` / `image` (etiketi tam yaz) |
| `docker run IMAGE arg1 arg2` | `--arg=arg1 --arg=arg2` / `args` (imajın ENTRYPOINT'i kalır) |
| `--entrypoint X` / komut tamamen değişecekse | `--komut "..."` → `command: ["sh","-c","..."]` (ENTRYPOINT'i de ezer) |
| `-e K=V`, `--env-file` | `--env K=V` / `env` |
| `-p 8080:80` | `--port 80` (yalnızca konteyner portu önemlidir) / `ports`, `web_port` |
| `-v veri:/var/lib/x` | `--volume N --mount /var/lib/x` / `storage` |
| `--gpus all` | MIG SKU |
| `--restart always` | Kubernetes zaten yeniden başlatır |
| `-d` + uygulama yoksa `tail -f /dev/null` | `--acik-tut` |
| `-u 1000` | `run_as_user` |

Örnek: `docker run -d -p 8000:8000 -e HF_TOKEN=... -v hf:/root/.cache/huggingface --gpus all vllm/vllm-openai:v0.28.0 --model Qwen/Qwen2.5-7B-Instruct-AWQ`

```bash
K katalog                                    # alınabilir MIG paketi
K pod-ac --ad llm --sku h200-1g18 --imaj vllm/vllm-openai:v0.28.0 --internet \
         --volume 40 --mount /data --env HF_HOME=/data/hf --env HF_TOKEN=... \
         --arg=--model --arg=Qwen/Qwen2.5-7B-Instruct-AWQ --port 8000 --dis-erisim
```

`-` ile başlayan değerleri `--arg=--model` biçiminde yaz (`--arg --model` hata verir). Panelin aynı iş için hazır tanımı: `K sablonlar --goster vllm-mig`.

## docker compose

1. Her servis bir pod. Pod adını servis adından türet: `db` servisi → `db` pod'u → diğer pod'lar ona `db-svc:5432` ile ulaşır. Compose'taki `db:5432` gibi adresleri env'de `db-svc:5432` yap.
2. Ağa açılan her servise `ports` ver (dışarı açılmayacak olsa bile; servis kaydı buna bağlı).
3. `depends_on` sırasını elle uygula: bağımlı pod'u açmadan önce öncekinin hazır olduğunu kontrol et (`K calistir --pod db "pg_isready"`). Komutun içine bekleme döngüsü yazacaksan önce imajda hangi araç olduğuna bak: `nc`, `curl`, `getent` çoğu imajda yoktur (LiteLLM imajında üçü de yok) ve döngü sonsuza kadar sürer. Python'lu imajda `python3 -c "import socket; socket.create_connection(('db-svc', 5432), 3)"` kullan.
4. Dışarı yalnızca kullanıcının tarayıcıda açacağı servisi aç (`expose_ingress`, tek `web_port`).
5. Uygulama kendi adresini mutlak URL olarak üretiyorsa "public/base URL" ayarını `https://kptnpods.isnet.net.tr` yap; giriş sonrası yine `...kaptan.isnet.net.tr`'ye gidiyorsa `K relay-duzelt` (aşağıdaki LiteLLM örneği, `relay-duzeltme.md`).
6. `healthcheck` karşılığı yok; hazır olduğunu port/log ile sen kontrol edersin.
7. Gizli değerleri (`POSTGRES_PASSWORD`) rastgele üret, iki pod'a da env ile ver; sohbete yazma.

### Örnek: LiteLLM + Postgres (canlı denendi, Aralık 2026)

```yaml
services:
  db:
    image: postgres:16-alpine
    environment: {POSTGRES_USER: litellm, POSTGRES_PASSWORD: ${PW}, POSTGRES_DB: litellm}
    volumes: [pg:/var/lib/postgresql/data]
  litellm:
    image: ghcr.io/berriai/litellm:v1.90.2
    environment:
      DATABASE_URL: postgresql://litellm:${PW}@db:5432/litellm
      LITELLM_MASTER_KEY: ${MK}
      UI_USERNAME: admin
      UI_PASSWORD: ${UIP}
    ports: ["4000:4000"]
    depends_on: [db]
```

Kaptan karşılığı (iki `POST /pods`):

```json
{"name": "llm-db", "image": "postgres:16-alpine", "sku_code": "cpu.std-1",
 "env": {"POSTGRES_USER": "litellm", "POSTGRES_PASSWORD": "<PW>", "POSTGRES_DB": "litellm",
         "PGDATA": "/var/lib/postgresql/data/pgdata"},
 "ports": [{"container_port": 5432, "protocol": "TCP", "name": "pg"}],
 "storage": {"size": "5Gi", "mount_path": "/var/lib/postgresql/data", "access_mode": "ReadWriteOnce", "volume_type": "persistent"}}
```

```json
{"name": "llm-gw", "image": "ghcr.io/berriai/litellm:v1.90.2", "sku_code": "cpu.std-2",
 "allow_internet_egress": true,
 "ports": [{"container_port": 4000, "protocol": "TCP", "name": "http"}],
 "env": {"POSTGRES_PASSWORD": "<PW>", "LITELLM_MASTER_KEY": "<MK>", "UI_USERNAME": "admin", "UI_PASSWORD": "<UIP>",
         "DISABLE_SCHEMA_UPDATE": "true", "PROXY_BASE_URL": "https://kptnpods.isnet.net.tr"},
 "command": ["sh", "-lc", "apk add --no-cache nodejs npm >/dev/null 2>&1; export DATABASE_URL=\"postgresql://litellm:${POSTGRES_PASSWORD}@llm-db-svc:5432/litellm\"; until /app/.venv/bin/python3 -c \"import socket;socket.create_connection(('llm-db-svc',5432),3)\" 2>/dev/null; do echo db bekleniyor; sleep 3; done; cd /app && prisma db push --schema=./schema.prisma --accept-data-loss --skip-generate && exec litellm --port 4000 --num_workers 1"]}
```

Sonra dışarı açmak için: `K relay-duzelt --pod llm-gw --port 4000` ve kullanıcıya `K erisim --pod llm-gw-relay` bağlantısı.

Bu örnekte karşılaşılan tuzaklar, başka uygulamalarda da aynı biçimde çıkar:

- **Tablolar yok → giriş 500.** `prisma db push` kendine Node.js indirmeye çalışıyor ve en yeni sürüm adı (`27.0.0-alpha`) yüzünden çöküyordu; `DISABLE_SCHEMA_UPDATE=true` olduğu için LiteLLM de tabloları kurmuyordu. Arayüz açılıyor, giriş `500` veriyordu. Çözüm: `apk add nodejs npm` ile sistem Node'u. Teşhis içeriden yapıldı: `curl` ile `/key/list` → "table ... does not exist".
- **Giriş sonrası "siteye ulaşılamıyor".** LiteLLM yönlendirmeyi relay'in ilettiği iç adrese (`http://<pod>-<hash>.kaptan.isnet.net.tr/ui/...`) yapıyordu; o adres dışarıdan çözülmez. `PROXY_BASE_URL=https://kptnpods.isnet.net.tr` ile düzeldi.
- **`/ui` → iç adres.** `PROXY_BASE_URL` giriş yönlendirmesini düzeltti ama web çatısının `/ui` → `/ui/` yönlendirmesi yine iç adrese gitti. Önüne `relay-duzelt` nginx pod'u konunca düzeldi (`relay-duzeltme.md`).
- **Bekleme döngüsü bitmedi.** `until nc -z ...` yazılmıştı; imajda `nc` yok. Python soketiyle değiştirildi.
- **Bellek.** Panel şablonu 6 vCPU/8 GiB ve 4 worker ister; CPU paketleri en çok 4 GiB. `--num_workers 1` ile `cpu.std-2`'de çalıştı.

Ağ sorunu sanılıp nginx ya da ek proxy pod'u eklemek bu sorunların hiçbirini çözmez. Önce `sorun-giderme.md` → "Arayüz açılmıyor" sırasını uygula.

## Kubernetes YAML

| Kubernetes | Kaptan |
|---|---|
| Deployment/StatefulSet, tek konteyner | Bir pod. `replicas: N` → N ayrı pod |
| `resources.requests/limits`, `nvidia.com/gpu`, `nodeSelector` | SKU |
| Service | Otomatik `<pod-adı>-svc` (ports verildiyse). Servis adını özel seçemezsin; istemcilerin env'ini buna göre yaz |
| Ingress | `expose_ingress` + `web_port` (relay, tek HTTP port) |
| ConfigMap | Küçük dosyalar için `files`, değerler için `env` |
| Secret | `env` ya da panelde gizli değişkenli env grubu (`env_group_ids`) |
| PersistentVolumeClaim | `storage` (yeni) ya da `pvc_id` + `mount_path` (var olan, `K volumeler`) |
| initContainers, sidecar | Yok. İşi ana komutun başına ekle (`sh -c "hazırlık && exec uygulama"`) ya da ayrı pod yap |
| Job / CronJob | Pod içinde `arkaplan`; zamanlama gerekiyorsa pod içinde döngü (`while true; do iş; sleep 3600; done`) |
| `securityContext.runAsUser` | `run_as_user`, `run_as_group` |
| `hostPath`, `hostNetwork`, `privileged`, DaemonSet, CRD/operatörler, Helm chart'ları | Karşılığı yok. Helm chart'ı ise içindeki Deployment'ları tek tek pod'a çevir |

## Çevirdikten sonra kontrol listesi

1. `K pod-ac ... --kuru` ile gövdeye bak; sırlar maskelenir.
2. Açınca `K durum` → `Running`, `restart_count` artmıyor.
3. İçeriden port: `K calistir --pod X "wget -qO- -T5 http://127.0.0.1:PORT/ | head -c 200"` (wget yoksa `curl`, o da yoksa `python3 -c`).
4. Başka pod'dan erişim gerekiyorsa o pod'dan `<pod-adı>-svc:PORT`.
5. Dışarıdan: `K erisim` → bağlantıyı tarayıcıda aç; giriş ve bir alt sayfa dene.
