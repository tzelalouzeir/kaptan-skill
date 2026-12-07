#!/usr/bin/env python3
"""Gao Kaptan (kaptan.isnet.net.tr) komut satırı istemcisi.

Yalnızca Python standart kütüphanesi kullanır; pip kurulumu gerekmez.
Sırları ve API cevaplarındaki erişim token'larını ekrana yazmaz.

    python3 kaptan.py kurulum                       # ilk kez: giriş bilgileri (parola gizli sorulur)
    python3 kaptan.py doktor                        # her şey yolunda mı
    python3 kaptan.py giris                         # bilgileri dener, token'ı önbelleğe alır
    python3 kaptan.py katalog                       # satın alınabilir paketler (SKU)
    python3 kaptan.py projeler | podlar | volumeler | bakiye | zonlar
    python3 kaptan.py pod-ac --ad deneme --sku cpu.std-1 --imaj python:3.11-slim --acik-tut
    python3 kaptan.py durum  [--pod AD]
    python3 kaptan.py calistir "nvidia-smi -L"      # en çok 300 sn
    python3 kaptan.py arkaplan egitim "python train.py"   # saatler sürebilir, log'a yazar
    python3 kaptan.py izle egitim                   # log sonu + bitti mi
    python3 kaptan.py izle egitim --bitince-uyut    # bitene kadar takip et, sonra pod'u uyut
    python3 kaptan.py gonder yerel.tgz /data/yerel.tgz
    python3 kaptan.py al /data/sonuc.tgz sonuc.tgz
    python3 kaptan.py llm "Merhaba"                 # OpenAI uyumlu Qwen çağrısı

Ayarlar (öncelik sırasıyla): ortam değişkenleri, çalışma klasöründeki .env,
~/.config/kaptan/kaptan.env. Anahtarlar: KAPTAN_USERNAME, KAPTAN_PASSWORD,
KAPTAN_API_KEY (yalnız llm), KAPTAN_PROJE, KAPTAN_POD, KAPTAN_ZONE, KAPTAN_URL.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shlex
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

SURUM = "1.3.0"
AYAR_DOSYASI = Path.home() / ".config" / "kaptan" / "kaptan.env"
TOKEN_DOSYASI = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "kaptan" / "token.json"
PARCA = 100_000          # gonder: exec başına base64 karakteri (tek argüman sınırı ~128 KB)
AL_PARCA = 90_000        # al: exec başına ham bayt (base64 sonrası ~120 KB)
EXEC_UST_SINIR = 300     # /exec ve /exec/job timeout üst sınırı (API 300'den büyüğünü 422 ile reddeder)
GIZLI = re.compile(r"token|secret|password|parola|api_key|apikey|authorization", re.I)


class KaptanHata(RuntimeError):
    pass


# ----------------------------------------------------------------- ayarlar

def _dosya_oku(f: Path) -> dict[str, str]:
    if not f.is_file():
        return {}
    d = {}
    for s in f.read_text(encoding="utf-8").splitlines():
        s = s.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            d[k.strip().removeprefix("export ").strip()] = v.strip().strip('"').strip("'")
    return d


def ayar(ad: str, varsayilan: str | None = None) -> str | None:
    if os.environ.get(ad):
        return os.environ[ad]
    for f in (Path.cwd() / ".env", AYAR_DOSYASI):
        v = _dosya_oku(f).get(ad)
        if v:
            return v
    return varsayilan


def taban() -> str:
    return (ayar("KAPTAN_URL") or "https://kaptan.isnet.net.tr").rstrip("/") + "/api/v1"


# ----------------------------------------------------------------- HTTP

def _istek(yol: str, tok: str | None = None, veri=None, yontem: str | None = None,
           sure: int = 90, tekrar: bool = True):
    """(durum_kodu, gövde) döndürür. `tekrar=False`: ağ hatasında yeniden göndermez.

    Komut çalıştırma idempotent değildir: zaman aşımında yeniden göndermek aynı işi
    pod'da ikinci kez başlatır. Bu yüzden exec çağrıları tekrar=False ile yapılır.
    """
    h = {"Content-Type": "application/json", "User-Agent": f"kaptan-cli/{SURUM}"}
    if tok:
        h["Authorization"] = "Bearer " + tok
    govde = json.dumps(veri).encode() if veri is not None else None
    r = urllib.request.Request(taban() + yol, data=govde, headers=h, method=yontem)
    for deneme in range(4):
        try:
            with urllib.request.urlopen(r, timeout=sure) as x:
                ham = x.read()
                return x.status, (json.loads(ham) if ham else {})
        except urllib.error.HTTPError as e:
            ham = e.read().decode(errors="ignore")
            try:
                return e.code, json.loads(ham)
            except ValueError:
                return e.code, ham[:500]
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if not tekrar:
                raise KaptanHata(f"istek yanıt vermedi ve yeniden gönderilmedi ({e}). "
                                 "Komut pod'da hâlâ çalışıyor olabilir; uzun işler için `arkaplan` kullan.") from e
            if deneme == 3:
                raise KaptanHata(f"Kaptan'a ulaşılamadı: {e}") from e
            time.sleep(10 * (deneme + 1))


def _token_kaydet(d: dict, onceki_yenileme: str | None = None) -> str:
    TOKEN_DOSYASI.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(TOKEN_DOSYASI, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"token": d["access_token"],
                   "yenileme": d.get("refresh_token") or onceki_yenileme,
                   "bitis": time.time() + int(d.get("expires_in", 900)),
                   "url": taban()}, f)
    return d["access_token"]


def token(zorla_giris: bool = False) -> str:
    """Sıra: geçerli token → yenileme token'ı → login. Login 429 alırsa tekrar DENENMEZ."""
    d = {}
    if TOKEN_DOSYASI.exists() and not zorla_giris:
        try:
            d = json.loads(TOKEN_DOSYASI.read_text())
        except ValueError:
            d = {}
        if d.get("url") not in (None, taban()):
            d = {}
    if d.get("bitis", 0) > time.time() + 60:
        return d["token"]
    if d.get("yenileme"):
        s, c = _istek("/auth/refresh", veri={"refresh_token": d["yenileme"]})
        if s == 200 and isinstance(c, dict):
            return _token_kaydet(c.get("data", c), d["yenileme"])
    k, p = ayar("KAPTAN_USERNAME"), ayar("KAPTAN_PASSWORD")
    if not (k and p):
        raise KaptanHata("Giriş bilgisi yok. Kendi terminalinde çalıştır:\n"
                         f"  python3 {Path(__file__).resolve()} kurulum")
    s, c = _istek("/auth/login", veri={"email_or_username": k, "password": p})
    if s == 429:
        raise KaptanHata("Giriş hız sınırına takıldı (429). Bekle; tekrar tekrar denemek kilidi uzatır.")
    if s != 200:
        raise KaptanHata(f"Giriş başarısız ({s}): {_mesaj(c)}")
    return _token_kaydet(c.get("data", c))


def istek(yol: str, veri=None, yontem: str | None = None, sure: int = 90, tekrar: bool = True):
    """Token'lı istek. 429 (ör. /exec dakikada 20 istek) gelirse bekleyip yeniden dener."""
    s, j = 0, None
    for _ in range(8):
        s, j = _istek(yol, token(), veri, yontem, sure, tekrar)
        if s == 401:
            s, j = _istek(yol, token(zorla_giris=True), veri, yontem, sure, tekrar)
        if s != 429:
            return s, j
        m = re.search(r'"?retry_?after"?\s*[:=]\s*(\d+)', json.dumps(j) if not isinstance(j, str) else j, re.I)
        time.sleep(max(int(m.group(1)) if m else 10, 3) + 1)
    return s, j


def _mesaj(j) -> str:
    if isinstance(j, dict):
        m = j.get("error") or j.get("message") or j.get("detail") or ""
        if j.get("fields"):
            m += " | alanlar: " + json.dumps(j["fields"], ensure_ascii=False)
        if j.get("ref"):
            m += f" (ref {j['ref']})"
        return str(m) or json.dumps(j, ensure_ascii=False)[:400]
    return str(j)[:400]


def veri(cevap):
    s, j = cevap
    if s >= 300:
        raise KaptanHata(f"API {s}: {_mesaj(j)}")
    return j.get("data", j) if isinstance(j, dict) else j


def temizle(o):
    """Ekrana basmadan önce token/parola benzeri alanları maskeler."""
    if isinstance(o, dict):
        return {k: ("***" if GIZLI.search(k) and v else temizle(v)) for k, v in o.items()}
    if isinstance(o, list):
        return [temizle(x) for x in o]
    return o


def yaz(o) -> None:
    print(json.dumps(temizle(o), ensure_ascii=False, indent=1))


# ----------------------------------------------------------------- çözümleme

def projeler() -> list[dict]:
    d = veri(istek("/projects"))
    return d if isinstance(d, list) else d.get("projects", [])


def proje_id(ad: str | None = None) -> str:
    ad = ad or ayar("KAPTAN_PROJE")
    ps = projeler()
    if ad:
        for p in ps:
            if ad in (p.get("name"), p.get("id")):
                return p["id"]
        raise KaptanHata(f"'{ad}' projesi yok. Var olanlar: {[p.get('name') for p in ps]}")
    if len(ps) == 1:
        return ps[0]["id"]
    if not ps:
        t = veri(istek("/tenants/my-tenant"))
        if t and t.get("id"):
            return t["id"]
        raise KaptanHata("Hiç proje yok. Panelden bir proje oluştur ya da `proje-ac` kullan.")
    raise KaptanHata(f"Birden çok proje var, --proje ver ya da KAPTAN_PROJE ayarla: {[p.get('name') for p in ps]}")


def podlar(tenant: str) -> list[dict]:
    d = veri(istek(f"/pods?tenant_id={tenant}"))
    return d.get("pods", []) if isinstance(d, dict) else d


def pod_bul(ad: str | None = None, proje: str | None = None) -> dict:
    ad = ad or ayar("KAPTAN_POD")
    ps = podlar(proje_id(proje))
    if ad:
        for p in ps:
            if ad in (p.get("name"), p.get("id")):
                return p
        raise KaptanHata(f"'{ad}' pod'u yok. Bu projedekiler: {[p.get('name') for p in ps]}")
    if len(ps) == 1:
        return ps[0]
    raise KaptanHata(f"Hangi pod? --pod ver ya da KAPTAN_POD ayarla: {[p.get('name') for p in ps]}")


def zone(z: str | None = None) -> str:
    z = z or ayar("KAPTAN_ZONE")
    if z:
        return z
    zs = veri(istek("/zones"))
    zs = zs.get("zones", zs) if isinstance(zs, dict) else zs
    uygun = [x["zone_id"] for x in zs if x.get("user_deployable", True) and x.get("status", "online") == "online"]
    if not uygun:
        raise KaptanHata("Dağıtıma açık zone bulunamadı.")
    return uygun[0]


def katalog(z: str | None = None) -> list[dict]:
    q = f"?zone_id={urllib.parse.quote(z)}" if z else ""
    return veri(istek(f"/skus/catalog{q}")).get("skus", [])


# ----------------------------------------------------------------- pod içi komut

def calistir(komut: str, pod_id: str, sure: int = 120) -> dict:
    sure = max(1, min(int(sure), EXEC_UST_SINIR))
    d = veri(istek(f"/pods/{pod_id}/exec", {"command": komut, "timeout": sure}, "POST",
                   sure=sure + 30, tekrar=False))
    return {k: d.get(k) for k in ("stdout", "stderr", "exit_code", "duration_ms")}


def _sh(komut: str, pod_id: str, sure: int = 120) -> str:
    r = calistir(komut, pod_id, sure)
    if r["exit_code"] not in (0, None):
        raise KaptanHata(f"pod komutu {r['exit_code']} ile bitti: {(r['stderr'] or r['stdout'] or '')[-400:]}")
    return r["stdout"] or ""


LOG_DIZIN = 'D="${KAPTAN_LOG_DIR:-}"; [ -n "$D" ] || { [ -d /data ] && D=/data/log || D=/tmp/kaptan-log; }; mkdir -p "$D"'


def arkaplan(isim: str, komut: str, pod_id: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9._-]+", isim):
        raise KaptanHata("İş adı yalnızca harf, rakam, . _ - içerebilir (ilk argüman ad, ikincisi komut).")
    # Alt kabuk: komut `exit N` ile bitse de bitiş satırı yazılır.
    ic = f"( {komut}\n); echo KAPTAN_BITTI_$? >> \"$L\""
    kabuk = (f'{LOG_DIZIN}; L="$D/{isim}.log"; export L; '
             f'setsid nohup sh -c {shlex.quote(ic)} > "$L" 2>&1 < /dev/null & echo "$L"')
    return _sh(kabuk, pod_id, 30).strip()


def izle(isim: str, pod_id: str, satir: int = 40) -> dict:
    out = _sh(f'{LOG_DIZIN}; L="$D/{isim}.log"; [ -f "$L" ] || {{ echo YOK; exit 0; }}; tail -n {int(satir)} "$L"', pod_id, 30)
    if out.strip() == "YOK":
        raise KaptanHata(f"'{isim}' için log yok (pod yeniden başladıysa /tmp altındaki log silinmiş olabilir).")
    m = re.search(r"KAPTAN_BITTI_(\d+)", out)
    return {"bitti": bool(m), "cikis_kodu": int(m.group(1)) if m else None, "log": out}


def izle_bekle(isim: str, pod_id: str, aralik: int = 120, en_cok_saat: float = 72,
               bitince_uyut: bool = False) -> dict:
    """İş bitene kadar bilgisayardan takip eder; istenirse bitince pod'u uyutur (ücret durur)."""
    aralik = max(30, int(aralik))
    bitis = time.time() + en_cok_saat * 3600
    son = ""
    while True:
        p = veri(istek(f"/pods/{pod_id}"))
        if p.get("phase") != "Running" or p.get("status") not in (None, "running"):
            raise KaptanHata(f"Pod artık çalışmıyor (status={p.get('status')}, phase={p.get('phase')}); iş yarıda kalmış olabilir. "
                             "`durum`, `olaylar`, `loglar` ile bak.")
        r = izle(isim, pod_id, 5)
        satir = next((x for x in reversed(r["log"].strip().splitlines()) if x.strip()), "")
        if satir != son:
            print(f"[{time.strftime('%H:%M')}] {satir[-160:]}", file=sys.stderr, flush=True)
            son = satir
        if r["bitti"]:
            break
        if time.time() > bitis:
            raise KaptanHata(f"{en_cok_saat} saat doldu, iş hâlâ sürüyor; pod açık bırakıldı.")
        time.sleep(aralik)
    sonuc = {"bitti": True, "cikis_kodu": r["cikis_kodu"]}
    if bitince_uyut:
        veri(istek(f"/pods/{pod_id}/sleep", {}, "POST"))
        sonuc["uyutuldu"] = True
        sonuc["not"] = "Ücret durdu. Konteyner diski silindi; volume (/data) duruyor."
    return sonuc


def gonder(yerel: str, uzak: str, pod_id: str) -> int:
    veri_b = Path(yerel).read_bytes()
    b = base64.b64encode(veri_b).decode()
    gecici = shlex.quote(uzak + ".b64")
    _sh(f"mkdir -p \"$(dirname {shlex.quote(uzak)})\" && : > {gecici}", pod_id, 30)
    toplam = max(1, -(-len(b) // PARCA))
    for n, i in enumerate(range(0, len(b), PARCA), 1):
        _sh(f"printf %s '{b[i:i + PARCA]}' >> {gecici}", pod_id, 60)
        if toplam > 3:
            print(f"  parça {n}/{toplam}", file=sys.stderr)
    boyut = int(_sh(f"base64 -d {gecici} > {shlex.quote(uzak)} && rm {gecici} && wc -c < {shlex.quote(uzak)}", pod_id, 120))
    if boyut != len(veri_b):
        raise KaptanHata(f"boyut tutmadı: pod'da {boyut}, yerelde {len(veri_b)} bayt")
    return boyut


def al(uzak: str, yerel: str, pod_id: str) -> int:
    u = shlex.quote(uzak)
    boyut = int(_sh(f"wc -c < {u}", pod_id, 30))
    b = bytearray()
    toplam = max(1, -(-boyut // AL_PARCA))
    for n, i in enumerate(range(0, boyut, AL_PARCA), 1):
        b += base64.b64decode(_sh(f"dd if={u} bs={AL_PARCA} skip={i // AL_PARCA} count=1 2>/dev/null | base64 | tr -d '\\n'", pod_id, 60))
        if toplam > 3:
            print(f"  parça {n}/{toplam}", file=sys.stderr)
    if len(b) != boyut:
        raise KaptanHata(f"boyut tutmadı: {len(b)} != {boyut}")
    Path(yerel).parent.mkdir(parents=True, exist_ok=True)
    Path(yerel).write_bytes(b)
    return boyut


# ----------------------------------------------------------------- pod açma

def bakiye_durumu(ek_saatlik: float = 0.0) -> dict:
    """Bakiye, saatlik harcama ve bakiyenin kaç saat yeteceği (ek_saatlik: açılacak pod'un ücreti)."""
    d = veri(istek("/billing/balance"))
    bakiye = float(d.get("credit_balance") or 0)
    saatlik = float(d.get("estimated_hourly_cost") or 0) + float(ek_saatlik or 0)
    return {"bakiye_usd": d.get("credit_balance"), "saatlik_harcama_usd": round(saatlik, 4),
            "kac_saat_yeter": round(bakiye / saatlik, 1) if saatlik > 0 else None,
            "dusuk_bakiye": d.get("is_low_balance"), "aktif_pod": d.get("active_sessions")}


BAKIYE_UYARI_SAAT = 24


def _bakiye_uyarisi(fiyat: float) -> dict:
    try:
        b = bakiye_durumu(fiyat)
    except KaptanHata:
        return {}
    o = {"bakiye_usd": b["bakiye_usd"], "bakiye_kac_saat_yeter": b["kac_saat_yeter"]}
    if b["kac_saat_yeter"] is not None and b["kac_saat_yeter"] < BAKIYE_UYARI_SAAT:
        o["UYARI_BAKIYE"] = (f"Bu pod'la birlikte saatte ${b['saatlik_harcama_usd']} harcanacak; bakiye yaklaşık "
                             f"{b['kac_saat_yeter']} saat yeter. Bakiye bitince pod'lar askıya alınır. Kullanıcıya söyle.")
    return o


def pod_ac(a) -> dict:
    if not re.fullmatch(r"[a-z0-9]([a-z0-9-]{1,40}[a-z0-9])", a.ad):
        raise KaptanHata("Pod adı 3-42 karakter, küçük harf/rakam/tire olmalı, tireyle başlayıp bitmemeli.")
    tenant = proje_id(a.proje)
    z = zone(a.zone)

    # SKU artık zorunlu: SKU'suz istek 400 "Serbest kaynak (SKU'suz) dağıtım artık desteklenmiyor" alır.
    skular = katalog(z)
    sec = next((s for s in skular if s["sku_code"] == a.sku), None)
    satilabilir = [s["sku_code"] for s in skular if s.get("sellable")]
    if not sec:
        raise KaptanHata(f"'{a.sku}' paketi {z} zone'unda yok. Satın alınabilir olanlar: {satilabilir}")
    if not sec.get("sellable"):
        raise KaptanHata(f"'{a.sku}' şu an alınamıyor ({', '.join(sec.get('blocked_reasons') or ['?'])}). "
                         f"Satın alınabilir olanlar: {satilabilir}. Bekleme listesi: `kaptan.py bekleme-listesi {a.sku}`")
    if a.ad in [p.get("name") for p in podlar(tenant)]:
        raise KaptanHata(f"Bu projede '{a.ad}' adlı pod zaten var.")

    g: dict = {"tenant_id": tenant, "name": a.ad, "image": a.imaj, "zone_id": z, "sku_code": a.sku}
    if a.komut:
        g["command"] = ["sh", "-c", a.komut]
    elif a.acik_tut:
        g["command"] = ["sh", "-c", "sleep infinity"]
    if a.arg:
        g["args"] = a.arg
    if a.internet:
        g["allow_internet_egress"] = True
    if a.env:
        g["env"] = dict(e.split("=", 1) for e in a.env)
    if a.volume_id:
        g["pvc_id"] = a.volume_id
        g["mount_path"] = a.mount
    elif a.volume:
        boyut = a.volume if re.search(r"[A-Za-z]$", a.volume) else a.volume + "Gi"
        g["storage"] = {"size": boyut, "mount_path": a.mount, "access_mode": "ReadWriteOnce",
                        "volume_type": "persistent"}
    if a.port:
        g["ports"] = [{"container_port": a.port, "protocol": "TCP", "name": "http"}]
        g["web_port"] = a.port
        if a.dis_erisim:
            g["expose_ingress"] = True

    if a.kuru:
        return {"kuru_calisma": True, "govde": g, "saatlik_ucret_usd": sec.get("hourly_price"),
                **_bakiye_uyarisi(sec.get("hourly_price") or 0)}
    uyari = _bakiye_uyarisi(sec.get("hourly_price") or 0)

    return _olustur(g, sec, a.bekleme, bool(a.volume or a.volume_id), a.mount, uyari)


def _olustur(g: dict, sec: dict, bekleme: int, volume_var: bool, mount: str, uyari: dict) -> dict:
    """POST /pods, Running'i bekle, volume'ün gerçekten bağlandığını doğrula."""
    d = veri(istek("/pods", g, "POST", sure=180, tekrar=False))
    pid = d.get("id")
    sonuc = {"id": pid, "name": d.get("name"), "status": d.get("status"), "zone_id": g.get("zone_id"),
             "sku_code": g.get("sku_code"), "saatlik_ucret_usd": sec.get("hourly_price"), **uyari}
    if bekleme and pid:
        bitis = time.time() + bekleme
        while time.time() < bitis:
            p = veri(istek(f"/pods/{pid}"))
            sonuc.update(status=p.get("status"), phase=p.get("phase"))
            if p.get("phase") == "Running":
                break
            if p.get("status") in ("failed", "error") or p.get("phase") == "Failed":
                sonuc["mesaj"] = p.get("message") or p.get("reason")
                break
            time.sleep(5)
        else:
            sonuc["uyari"] = "Bekleme süresi doldu; `olaylar` ve `loglar` ile bak."
    if volume_var and pid:
        # Proje depolama kotası doluysa API pod'u açar ama volume'ü SESSİZCE atlar.
        p = veri(istek(f"/pods/{pid}"))
        sonuc["pvc_id"] = p.get("pvc_id")
        if not p.get("pvc_id"):
            sonuc["UYARI_VOLUME_YOK"] = (f"Pod açıldı ama {mount} bağlanmadı; büyük olasılıkla proje depolama kotası dolu. "
                                         "`volumeler` ile kullanılmayanları gör, kullanıcıya sor; sonra bu pod'u silip yeniden aç.")
    return sonuc


# ----------------------------------------------------------------- panel şablonları

SABLON_DOSYASI = Path(__file__).resolve().parent.parent / "reference" / "sablonlar.json"
_HARF = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"


def sablonlar() -> list[dict]:
    return json.loads(SABLON_DOSYASI.read_text(encoding="utf-8"))["sablonlar"]


def _uret(deger: str) -> str:
    """Panelin {{generate.password}}, {{generate.hex:N}}, {{generate.uuid}} yer tutucularını doldurur."""
    import secrets
    import uuid

    def r(m):
        if m.group(1) == "password":
            return "".join(secrets.choice(_HARF) for _ in range(24))
        if m.group(1) == "uuid":
            return str(uuid.uuid4())
        n = max(16, int(m.group(2) or 0))
        return secrets.token_hex((n + 1) // 2)[:n]
    return re.sub(r"\{\{generate\.(password|uuid|hex)(?::(\d+))?\}\}", r, deger)


def sablon_sku(c: dict, skular: list[dict]) -> str | None:
    """Şablonun kaynak isteğine yeten, şu an alınabilir en ucuz paket."""
    gpu = c.get("gpu_type") or "none"
    uygun = []
    for s in skular:
        sh = s.get("shape") or {}
        if not s.get("sellable"):
            continue
        if gpu == "none" and s.get("family") != "cpu":
            continue
        if gpu != "none" and not (sh.get("gpu_count") or sh.get("mig_profile")):
            continue
        if gpu == "mig" and c.get("mig_profile"):
            istenen = int(re.search(r"(\d+)gb", c["mig_profile"]).group(1)) if re.search(r"(\d+)gb", c["mig_profile"]) else 0
            var = re.search(r"(\d+)gb", str(sh.get("mig_profile") or ""))
            if sh.get("mig_profile") and var and int(var.group(1)) < istenen:
                continue
        if (sh.get("memory_gib") or 0) < (c.get("memory_gb") or 0) and gpu == "none" and s.get("family") == "cpu":
            # CPU paketleri küçük: RAM'i yetmeyen paket yalnızca başka seçenek yoksa
            uygun.append((1, -(sh.get("memory_gib") or 0), s.get("hourly_price") or 0, s["sku_code"]))
            continue
        uygun.append((0, 0, s.get("hourly_price") or 0, s["sku_code"]))
    return min(uygun)[3] if uygun else None


def sablon_ac(a) -> dict:
    t = next((x for x in sablonlar() if x["slug"] == a.slug), None)
    if not t:
        raise KaptanHata(f"'{a.slug}' adlı şablon yok. Liste: kaptan.py sablonlar")
    durum = t.get("test", {}).get("durum")
    if durum in ("CALISMADI", "BAGIMLI") and not a.zorla:
        neden = "son testte çalışmadı" if durum == "CALISMADI" else "tek başına çalışmaz, başka pod ister"
        raise KaptanHata(f"'{a.slug}' şablonu {neden}: {' '.join(t.get('notlar', []))[:400]} Yine de denemek için --zorla.")
    if not re.fullmatch(r"[a-z0-9]([a-z0-9-]{1,40}[a-z0-9])", a.ad):
        raise KaptanHata("Pod adı 3-42 karakter, küçük harf/rakam/tire olmalı, tireyle başlayıp bitmemeli.")
    c = t["config"]
    tenant = proje_id(a.proje)
    z = zone(a.zone)
    skular = katalog(z)
    sku = a.sku or sablon_sku(c, skular)
    sec = next((s for s in skular if s["sku_code"] == sku), None)
    satilabilir = [s["sku_code"] for s in skular if s.get("sellable")]
    if not sec or not sec.get("sellable"):
        raise KaptanHata(f"Bu şablon için şu an alınabilir uygun paket yok (istenen: {sku or c.get('gpu_type')}). "
                         f"Alınabilir olanlar: {satilabilir}. Bekleme listesi: kaptan.py bekleme-listesi <sku>")
    if a.ad in [p.get("name") for p in podlar(tenant)]:
        raise KaptanHata(f"Bu projede '{a.ad}' adlı pod zaten var.")

    env, uretilen = {}, {}
    for k_, v in (c.get("environment") or {}).items():
        if isinstance(v, str) and "{{generate." in v:
            env[k_] = uretilen[k_] = _uret(v)
        else:
            env[k_] = v
    for e in a.env or []:
        k_, v = e.split("=", 1)
        env[k_] = v
    g: dict = {"tenant_id": tenant, "name": a.ad, "image": t["image"], "zone_id": z, "sku_code": sku}
    if c.get("expose_ingress"):
        g["expose_ingress"] = True
    if c.get("allow_internet_egress", True):    # panel: tanımsızsa açık
        g["allow_internet_egress"] = True
    if env:
        g["env"] = env
    for alan in ("web_port", "files", "command", "args"):
        if c.get(alan):
            g[alan] = c[alan]
    if c.get("ports"):
        g["ports"] = [{"container_port": p["containerPort"], "protocol": p.get("protocol") or "TCP", "name": p.get("name")}
                      for p in c["ports"]]
    vol = a.volume if a.volume is not None else (c.get("volume_storage_gb") or 0)
    mount = c.get("volume_mount_path") or "/data"
    if vol:
        g["storage"] = {"size": f"{int(vol)}Gi", "mount_path": mount, "access_mode": "ReadWriteOnce",
                        "volume_type": c.get("volume_type") or "persistent"}
    bos = [k_ for k_, v in env.items() if v == ""]
    degistir = [k_ for k_, v in env.items() if isinstance(v, str) and re.search(r"change.?me|changeme|your[-_]", v, re.I)]
    ek = {"sablon": a.slug, "port": c.get("web_port") or ((c.get("ports") or [{}])[0].get("containerPort")),
          "test_durumu": durum, "ilk_hazirlik_sn": t.get("test", {}).get("hazir_sn"), "notlar": t.get("notlar", [])}
    if durum == "DENENMEDI":
        ek["UYARI_DENENMEDI"] = "Bu şablon bu araçla denenmedi; açıldıktan sonra port ve logları kontrol et."
    if bos:
        ek["bos_env"] = bos
    if degistir:
        ek["UYARI_SABIT_SIR"] = (f"{', '.join(degistir)} şablonda sabit bir yer tutucu ('change-me' vb.). "
                                 "Rastgele bir değer üretip --env ile ver: --env K=$(openssl rand -hex 24)")
    if a.kuru:
        gizli = {**g, "env": {k_: ("***" if k_ in uretilen else v) for k_, v in env.items()}} if env else g
        gizli = {**gizli, "files": [{"path": f["path"], "content": f"<{len(f.get('content', ''))} karakter>"} for f in g.get("files", [])]} \
            if g.get("files") else gizli
        return {"kuru_calisma": True, "govde": gizli, "saatlik_ucret_usd": sec.get("hourly_price"), **ek,
                **_bakiye_uyarisi(sec.get("hourly_price") or 0)}
    if a.relay_duzelt and not ek["port"]:
        raise KaptanHata("Bu şablonun portu yok; --relay-duzelt yalnızca web arayüzü olan şablonlarda anlamlı.")
    uyari = _bakiye_uyarisi(sec.get("hourly_price") or 0)
    sonuc = _olustur(g, sec, a.bekleme, bool(vol), mount, uyari)
    if a.relay_duzelt and sonuc.get("id"):
        import types
        r = relay_duzelt(types.SimpleNamespace(pod=a.ad, proje=a.proje, port=int(ek["port"]), ad=None, sku="cpu.std-1",
                                               zone=a.zone, bekleme=a.bekleme, kuru=False))
        sonuc["relay_pod"] = r.get("name")
        sonuc["erisim"] = f"Kullanıcı {r.get('name')} pod'unun bağlantısını kullanır: kaptan.py erisim --pod {r.get('name')}"
    if uretilen:
        dosya = AYAR_DOSYASI.parent / f"sablon-{a.ad}.env"
        dosya.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(dosya, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write("".join(f"{k_}={v}\n" for k_, v in uretilen.items()))
        sonuc["uretilen_sirlar"] = f"{', '.join(uretilen)} → {dosya} (izin 600; sohbete yapıştırma)"
    return {**sonuc, **ek}


# ----------------------------------------------------------------- relay düzeltme (nginx)

RELAY_NGINX_IMAJ = "nginx:1.31.4"
RELAY_NGINX_PORT = 8080


def relay_nginx_conf(upstream: str, dinle: int = RELAY_NGINX_PORT) -> str:
    """Relay arkasında iç adrese yönlendiren uygulamalar için nginx yapılandırması.

    Kaptan relay'i uygulamaya tarayıcının gördüğü kptnpods adresini değil pod'un iç adresini
    (<pod>-<hash>.kaptan.isnet.net.tr) iletir. Uygulama bu adresle mutlak yönlendirme yapınca
    tarayıcı dışarıdan çözülmeyen adrese gider. proxy_redirect bu yönlendirmeleri göreli yapar;
    absolute_redirect off olmadan nginx göreli adresi kendi host:port'uyla yeniden mutlak yapar.
    """
    return f"""user root;
worker_processes 1;
pid /tmp/nginx.pid;
error_log /dev/stderr warn;
events {{}}
http {{
  access_log off;
  absolute_redirect off;
  client_max_body_size 1g;
  map $http_upgrade $connection_upgrade {{ default upgrade; '' close; }}
  server {{
    listen {dinle};
    location / {{
      proxy_pass http://{upstream};
      proxy_http_version 1.1;
      proxy_set_header Host $host;
      proxy_set_header X-Forwarded-Proto https;
      proxy_set_header Upgrade $http_upgrade;
      proxy_set_header Connection $connection_upgrade;
      proxy_buffering off;
      proxy_read_timeout 3600s;
      proxy_send_timeout 3600s;
      proxy_redirect ~^https?://[^/]+\\.kaptan\\.isnet\\.net\\.tr(?::\\d+)?(/.*)$ $1;
    }}
  }}
}}
"""


def relay_duzelt(a) -> dict:
    """Hedef pod'un önüne ayrı bir nginx pod'u açar; dışarıdan bu pod'un bağlantısı kullanılır."""
    hedef = pod_bul(a.pod, a.proje)
    tenant = hedef.get("tenant_id") or proje_id(a.proje)
    ad = a.ad or (hedef["name"][:36] + "-relay")
    if not re.fullmatch(r"[a-z0-9]([a-z0-9-]{1,40}[a-z0-9])", ad):
        raise KaptanHata(f"Pod adı uygun değil: {ad}. --ad ile ver.")
    if ad in [p.get("name") for p in podlar(tenant)]:
        raise KaptanHata(f"Bu projede '{ad}' adlı pod zaten var.")
    z = zone(a.zone)
    skular = katalog(z)
    sec = next((s for s in skular if s["sku_code"] == a.sku), None)
    if not sec or not sec.get("sellable"):
        raise KaptanHata(f"'{a.sku}' şu an alınamıyor. Alınabilir: {[s['sku_code'] for s in skular if s.get('sellable')]}")
    upstream = f"{hedef['name']}-svc:{a.port}"
    g = {"tenant_id": tenant, "name": ad, "image": RELAY_NGINX_IMAJ, "zone_id": z, "sku_code": a.sku,
         "command": ["nginx", "-c", "/etc/kaptan-relay.conf", "-g", "daemon off;"],
         "files": [{"path": "/etc/kaptan-relay.conf", "content": relay_nginx_conf(upstream)}],
         "ports": [{"container_port": RELAY_NGINX_PORT, "protocol": "TCP", "name": "http"}],
         "web_port": RELAY_NGINX_PORT, "expose_ingress": True, "allow_internet_egress": True}
    if a.kuru:
        return {"kuru_calisma": True, "govde": {**g, "files": [{"path": "/etc/kaptan-relay.conf", "content": "<nginx yapılandırması>"}]},
                "upstream": upstream, "saatlik_ucret_usd": sec.get("hourly_price")}
    sonuc = _olustur(g, sec, a.bekleme, False, "", _bakiye_uyarisi(sec.get("hourly_price") or 0))
    sonuc.update({"upstream": upstream,
                  "sonraki_adim": f"Hedef pod `ports` ile {a.port} portunu açmış olmalı. Bağlantı: kaptan.py erisim --pod {ad}. "
                                  f"Kullanıcı artık {hedef['name']} yerine {ad} bağlantısını kullanır. "
                                  f"nginx loglarında 'host not found in upstream' varsa hedefin servisi yok (ports verilmemiş)."})
    return sonuc


# ----------------------------------------------------------------- kurulum, doktor

def _ayar_yaz(degerler: dict[str, str]) -> None:
    """kaptan.env'i 600 izinle yazar; dosyadaki diğer anahtarları korur."""
    eski = _dosya_oku(AYAR_DOSYASI)
    eski.update({k: v for k, v in degerler.items() if v is not None})
    AYAR_DOSYASI.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(AYAR_DOSYASI.parent, 0o700)
    fd = os.open(AYAR_DOSYASI, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("# Gao Kaptan ayarları. Paylaşma, git'e koyma. `kaptan.py kurulum` ile güncellenir.\n")
        for k in sorted(eski):
            f.write(f"{k}={eski[k]}\n")
    os.chmod(AYAR_DOSYASI, 0o600)


def kurulum() -> None:
    """Etkileşimli ilk kurulum: kullanıcı adı, gizli parola, giriş testi, varsayılan proje, LLM anahtarı."""
    import getpass
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise KaptanHata("`kurulum` parolayı gizli sorar; kendi terminalinde çalıştır:\n"
                         f"  python3 {Path(__file__).resolve()} kurulum")
    eski = _dosya_oku(AYAR_DOSYASI)
    print("Gao Kaptan kurulumu. Hesabın yoksa önce https://kaptan.isnet.net.tr adresinde kayıt ol "
          "ve e-postanı doğrula.\nBilgiler yalnızca bu bilgisayarda, "
          f"{AYAR_DOSYASI} dosyasında (izin 600) tutulur.\n")
    k = input(f"Kullanıcı adı veya e-posta [{eski.get('KAPTAN_USERNAME', '')}]: ").strip() or eski.get("KAPTAN_USERNAME", "")
    p = getpass.getpass("Parola (yazarken görünmez; boş = eskisini koru): ") or eski.get("KAPTAN_PASSWORD", "")
    if not (k and p):
        raise KaptanHata("Kullanıcı adı ve parola gerekli.")
    print("Giriş deneniyor...")
    s, c = _istek("/auth/login", veri={"email_or_username": k, "password": p})
    if s == 429:
        raise KaptanHata("Çok fazla deneme (429). Bir süre bekle; üst üste denemek kilidi uzatır.")
    if s != 200:
        raise KaptanHata(f"Giriş başarısız ({s}): {_mesaj(c)}. E-posta doğrulandı mı, parola doğru mu? "
                         "Parolayı unuttuysan panelden sıfırla.")
    _token_kaydet(c.get("data", c))
    _ayar_yaz({"KAPTAN_USERNAME": k, "KAPTAN_PASSWORD": p})
    print("Giriş tamam, bilgiler kaydedildi.\n")

    ps = projeler()
    if ps:
        print("Projelerin:")
        for i, pr in enumerate(ps, 1):
            print(f"  {i}. {pr.get('name')}")
        if len(ps) > 1:
            sec = input("Varsayılan proje numarası (boş = her seferinde sor): ").strip()
            if sec.isdigit() and 1 <= int(sec) <= len(ps):
                _ayar_yaz({"KAPTAN_PROJE": ps[int(sec) - 1]["name"]})
    else:
        print("Henüz proje yok; ilk pod'da kişisel proje kullanılır ya da panelden proje oluştur.")

    print("\nLLM (Qwen) kullanacaksan API anahtarı gerekir: Panel → LLM Servisi → Anahtarlar → yeni anahtar.")
    anahtar = getpass.getpass("LLM API anahtarı (sk-..., boş = atla): ").strip()
    if anahtar:
        r = urllib.request.Request(taban() + "/inference/v1/models",
                                   headers={"Authorization": f"Bearer {anahtar}", "User-Agent": f"kaptan-cli/{SURUM}"})
        try:
            urllib.request.urlopen(r, timeout=30)
            _ayar_yaz({"KAPTAN_API_KEY": anahtar})
            print("Anahtar çalışıyor, kaydedildi.")
        except urllib.error.HTTPError as e:
            print(f"Anahtar reddedildi (HTTP {e.code}); kaydedilmedi.")
    print("\nHazır. Dene:  python3 kaptan.py doktor   ve   python3 kaptan.py katalog")


def doktor() -> int:
    """Kurulumu adım adım kontrol eder; her satır ✔ / ✘ ve ne yapılacağı."""
    sorun = 0

    def sat(ok: bool, metin: str, cozum: str = "") -> None:
        nonlocal sorun
        sorun += 0 if ok else 1
        print(f"{'✔' if ok else '✘'} {metin}" + (f"\n    → {cozum}" if not ok and cozum else ""))

    sat(sys.version_info >= (3, 9), f"Python {sys.version.split()[0]}", "Python 3.9 veya üstü kur")
    kaynak = ("ortam değişkeni" if os.environ.get("KAPTAN_USERNAME") else
              ".env (çalışma klasörü)" if _dosya_oku(Path.cwd() / ".env").get("KAPTAN_USERNAME") else
              str(AYAR_DOSYASI) if _dosya_oku(AYAR_DOSYASI).get("KAPTAN_USERNAME") else None)
    sat(bool(kaynak and ayar("KAPTAN_PASSWORD")), f"Giriş bilgisi: {kaynak or 'yok'}",
        f"Terminalde çalıştır: python3 {Path(__file__).resolve()} kurulum")
    if AYAR_DOSYASI.exists():
        izin = AYAR_DOSYASI.stat().st_mode & 0o777
        sat(izin & 0o077 == 0, f"{AYAR_DOSYASI} izni {oct(izin)[2:]}", f"chmod 600 {AYAR_DOSYASI}")
    try:
        s, _ = _istek("/zones", sure=20)
        sat(s in (200, 401), f"Kaptan'a erişim ({taban()})")
    except KaptanHata as e:
        sat(False, f"Kaptan'a erişim: {e}", "İnternet/VPN/proxy ayarını kontrol et")
        return 1
    if sorun:
        return 1
    try:
        token()
        sat(True, "Giriş")
    except KaptanHata as e:
        sat(False, f"Giriş: {e}")
        return 1
    try:
        ps = projeler()
        sat(bool(ps), f"Projeler: {[p.get('name') for p in ps]}", "Panelden bir proje oluştur")
        if ayar("KAPTAN_PROJE"):
            proje_id()
            sat(True, f"Varsayılan proje: {ayar('KAPTAN_PROJE')}")
        b = veri(istek("/billing/balance"))
        sat(float(b.get("credit_balance") or 0) > 0, f"Bakiye: ${b.get('credit_balance')} (USD)",
            "Bakiye sıfır: yeni pod açılamaz. Panel → Faturalandırma → Ödeme")
        al_ = [s["sku_code"] for s in katalog() if s.get("sellable")]
        sat(bool(al_), f"Şu an alınabilir paketler: {al_}", "Hiç stok yok; `bekleme-listesi` kullan ya da sonra dene")
    except KaptanHata as e:
        sat(False, str(e))
    if ayar("KAPTAN_API_KEY"):
        r = urllib.request.Request(taban() + "/inference/v1/models",
                                   headers={"Authorization": f"Bearer {ayar('KAPTAN_API_KEY')}", "User-Agent": f"kaptan-cli/{SURUM}"})
        try:
            urllib.request.urlopen(r, timeout=30)
            sat(True, "LLM API anahtarı")
        except urllib.error.HTTPError as e:
            sat(False, f"LLM API anahtarı reddedildi (HTTP {e.code})", "Panel → LLM Servisi → Anahtarlar")
    else:
        print("· LLM API anahtarı yok (yalnızca `llm` için gerekli)")
    print("\nHer şey yolunda." if not sorun else f"\n{sorun} sorun var.")
    return 1 if sorun else 0


# ----------------------------------------------------------------- komutlar

def hatirlat() -> int:
    """Oturum başı hatırlatması (SessionStart hook). Çalışan pod yoksa hiçbir şey yazmaz.

    Parolayla giriş YAPMAZ (her oturumda login 429 kilidine götürür); yalnızca önbellekteki
    token'ı ya da yenileme token'ını kullanır. Her hatada sessizce çıkar. KAPTAN_HATIRLATMA=0 kapatır.
    """
    if (ayar("KAPTAN_HATIRLATMA") or "1").strip().lower() in ("0", "hayir", "hayır", "false", "no", "off"):
        return 0
    try:
        d = json.loads(TOKEN_DOSYASI.read_text())
        if d.get("url") not in (None, taban()):
            return 0
        tok = d.get("token") if d.get("bitis", 0) > time.time() + 30 else None
        if not tok and d.get("yenileme"):
            s, c = _istek("/auth/refresh", veri={"refresh_token": d["yenileme"]}, sure=6, tekrar=False)
            tok = _token_kaydet(c.get("data", c), d["yenileme"]) if s == 200 and isinstance(c, dict) else None
        if not tok:
            return 0
        al_ = lambda yol: veri(_istek(yol, tok, sure=6, tekrar=False))  # noqa: E731
        calisan = []
        for pr in al_("/projects") or []:
            for p in al_(f"/pods?tenant_id={pr['id']}") or []:
                if p.get("status") == "running":
                    calisan.append((pr.get("name"), p.get("name"), p.get("sku_code"), float(p.get("hourly_cost") or 0)))
        if not calisan:
            return 0
        b = al_("/billing/balance")
        toplam = sum(x[3] for x in calisan)
        bakiye = float(b.get("credit_balance") or 0)
        liste = ", ".join(f"{x[1]} ({x[0]}, {x[2]}, ${x[3]:.2f}/saat)" for x in calisan[:6])
        yeter = f", bakiye ${bakiye:.2f} (yaklaşık {bakiye / toplam:.0f} saat yeter)" if toplam > 0 else ""
        print(f"Kaptan hatırlatma: {len(calisan)} pod çalışıyor ve ücret işliyor: {liste}. "
              f"Toplam yaklaşık ${toplam:.2f}/saat{yeter}. Kullanıcı Kaptan'dan söz ederse ya da uygun bir anda, "
              "kullanılmayan pod'ları uyutmayı/silmeyi önerebilirsin; kendiliğinden uyutma veya silme.")
    except Exception:  # noqa: BLE001 - hatırlatma hiçbir zaman oturumu bozmamalı
        return 0
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="kaptan.py", description="Gao Kaptan CLI", formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--surum", action="version", version=SURUM)
    alt = ap.add_subparsers(dest="alt_komut", required=True)

    def ekle(ad, yardim, pod=False, proje=False):
        p = alt.add_parser(ad, help=yardim)
        if pod:
            p.add_argument("--pod", help="pod adı veya id (varsayılan KAPTAN_POD)")
        if pod or proje:
            p.add_argument("--proje", help="proje adı veya id (varsayılan KAPTAN_PROJE)")
        return p

    ekle("kurulum", "ilk kurulum: giriş bilgileri (parola gizli sorulur), varsayılan proje, LLM anahtarı")
    ekle("doktor", "kurulumu ve hesabı kontrol et (giriş, proje, bakiye, stok)")
    ekle("hatirlat", "çalışan pod'lar ve saatlik harcama, tek satır (oturum başı hook'u için; parolayla giriş yapmaz)")
    ekle("giris", "giriş bilgilerini dene, token'ı önbelleğe al")
    p = ekle("cikis", "token önbelleğini sil"); p.add_argument("--hepsi", action="store_true", help="kayıtlı giriş bilgilerini de sil")
    ekle("zonlar", "zone listesi")
    p = ekle("katalog", "paketler (SKU): kaynak, saatlik ücret, stok"); p.add_argument("--zone"); p.add_argument("--hepsi", action="store_true", help="tükenenleri de göster")
    p = ekle("bekleme-listesi", "tükenmiş bir SKU için bekleme listesine yazıl"); p.add_argument("sku"); p.add_argument("--zone")
    ekle("projeler", "projeler")
    p = ekle("proje-ac", "yeni proje"); p.add_argument("ad"); p.add_argument("--zone")
    ekle("bakiye", "bakiye ve saatlik harcama")
    ekle("podlar", "projedeki podlar", proje=True)
    ekle("durum", "pod durumu (seçili alanlar)", pod=True)

    p = ekle("pod-ac", "yeni pod (SKU zorunlu)", proje=True)
    p.add_argument("--ad", required=True)
    p.add_argument("--sku", required=True, help="`katalog` çıktısındaki sku_code, ör. cpu.std-1, h200-1g18")
    p.add_argument("--imaj", required=True, help="ör. python:3.11-slim, pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime")
    p.add_argument("--zone")
    p.add_argument("--acik-tut", action="store_true", help="komutu `sleep infinity` yap (python/ubuntu gibi çıplak imajlar kendiliğinden kapanır)")
    p.add_argument("--komut", help="pod'un ana komutu, sh -c ile çalışır (imajın ENTRYPOINT'ini ezer)")
    p.add_argument("--arg", action="append", metavar="ARG", help="imajın ENTRYPOINT'ine argüman (docker run IMAJ arg1 arg2 gibi; tekrarlanabilir)")
    p.add_argument("--internet", action="store_true", help="dışarı internet çıkışını aç (pip/apt/git için gerekli)")
    p.add_argument("--volume", help="yeni kalıcı disk boyutu, ör. 20 veya 20Gi")
    p.add_argument("--volume-id", help="var olan volume'ün id'si (`volumeler`)")
    p.add_argument("--mount", default="/data", help="volume bağlama yolu (varsayılan /data)")
    p.add_argument("--env", action="append", metavar="K=V")
    p.add_argument("--port", type=int, help="uygulamanın dinlediği port (0.0.0.0'a bind olmalı)")
    p.add_argument("--dis-erisim", action="store_true", help="portu relay üzerinden dışarı aç")
    p.add_argument("--bekleme", type=int, default=300, help="Running olana kadar en çok kaç sn bekle (0: bekleme)")
    p.add_argument("--kuru", action="store_true", help="istek gövdesini göster, pod açma")

    p = ekle("sablonlar", "panel kataloğundaki şablonlar (örnek imaj/port/env/volume) ve test sonuçları")
    p.add_argument("--kategori"); p.add_argument("--ara", help="ad/açıklama/imajda ara"); p.add_argument("--goster", metavar="SLUG", help="tek şablonun tam tanımı")
    p = ekle("sablon-ac", "panel şablonundan pod aç (panelin gönderdiği isteğin aynısı)", proje=True)
    p.add_argument("slug", help="`sablonlar` çıktısındaki ad, ör. jupyter, vllm-mig, postgres")
    p.add_argument("--ad", required=True); p.add_argument("--sku", help="varsayılan: şablona yeten en ucuz alınabilir paket")
    p.add_argument("--zone"); p.add_argument("--env", action="append", metavar="K=V", help="şablon env'ini ez/ekle")
    p.add_argument("--volume", type=int, help="volume GiB (varsayılan şablonunki; 0 = volume yok)")
    p.add_argument("--bekleme", type=int, default=300); p.add_argument("--kuru", action="store_true")
    p.add_argument("--zorla", action="store_true", help="testte çalışmamış şablonu yine de aç")
    p.add_argument("--relay-duzelt", action="store_true",
                   help="önüne nginx pod'u da aç (uygulama girişten sonra iç adrese yönlendiriyorsa; bkz. relay-duzelt)")

    p = ekle("calistir", "pod'da kısa komut (≤300 sn)", pod=True); p.add_argument("cmd"); p.add_argument("--sure", type=int, default=120)
    p = ekle("arkaplan", "uzun iş: pod'da arka planda başlat, log'a yaz", pod=True); p.add_argument("isim"); p.add_argument("cmd")
    p = ekle("izle", "arka plan işinin log sonu ve bitip bitmediği", pod=True); p.add_argument("isim"); p.add_argument("--satir", type=int, default=40)
    p.add_argument("--bekle", action="store_true", help="iş bitene kadar takip et (bilgisayar açık kalmalı)")
    p.add_argument("--bitince-uyut", action="store_true", help="iş bitince pod'u uyut: ücret durur (--bekle içerir)")
    p.add_argument("--aralik", type=int, default=120, help="kontrol aralığı, sn (en az 30)")
    p.add_argument("--en-cok", type=float, default=72, help="en çok kaç saat beklenecek")
    p = ekle("gonder", "yerel dosyayı pod'a yükle", pod=True); p.add_argument("yerel"); p.add_argument("uzak")
    p = ekle("al", "pod'daki dosyayı indir", pod=True); p.add_argument("uzak"); p.add_argument("yerel")
    p = ekle("loglar", "konteyner logları", pod=True); p.add_argument("--satir", type=int, default=100)
    ekle("olaylar", "Kubernetes olayları (açılmayan pod için ilk bakılacak yer)", pod=True)
    for ad, y in (("baslat", "start"), ("durdur", "stop"), ("yeniden-baslat", "restart"), ("uyandir", "wakeup")):
        ekle(ad, f"pod {y}", pod=True)
    p = ekle("uyut", "uyut: faturalama durur, konteyner diski SİLİNİR, volume kalır", pod=True); p.add_argument("--dakika", type=int, help="şu kadar dakika sonra uyan")
    p = ekle("dis-erisim", "çalışan pod'un portunu relay ile dışarı aç", pod=True); p.add_argument("port", type=int)
    p = ekle("relay-duzelt", "uygulama girişten sonra iç adrese (*.kaptan.isnet.net.tr) yönlendiriyorsa önüne nginx pod'u aç", pod=True)
    p.add_argument("--port", type=int, required=True, help="hedef pod'da uygulamanın portu (pod `ports` ile açılmış olmalı)")
    p.add_argument("--ad", help="nginx pod'unun adı (varsayılan <pod>-relay)"); p.add_argument("--sku", default="cpu.std-1")
    p.add_argument("--zone"); p.add_argument("--bekleme", type=int, default=300); p.add_argument("--kuru", action="store_true")
    ekle("erisim", "relay erişim URL'si üret (token'ı yeniler; URL 600 izinli dosyaya yazılır)", pod=True)
    p = ekle("sil", "pod'u sil (geri alınamaz)", pod=True); p.add_argument("--evet", action="store_true", help="onay")
    p.add_argument("--volume-de", action="store_true", help="bağlı volume'ü de sil (veri gider)")
    ekle("volumeler", "volume listesi", proje=True)
    p = ekle("volume-ac", "kalıcı volume oluştur", proje=True); p.add_argument("ad"); p.add_argument("boyut", help="ör. 20Gi"); p.add_argument("--zone")
    p = ekle("volume-sil", "volume sil (veri gider)", proje=True); p.add_argument("id"); p.add_argument("--evet", action="store_true")

    p = ekle("llm", "Kaptan LLM'ine tek soru (KAPTAN_API_KEY)"); p.add_argument("metin", nargs="?", help="yoksa stdin")
    p.add_argument("--model", default="Qwen/Qwen3.6-35B-A3B-FP8"); p.add_argument("--sistem"); p.add_argument("--max", type=int, default=4000)
    p.add_argument("--dusun", action="store_true", help="düşünme modunu aç (max'ı en az 8000 yap)")
    ekle("modeller", "LLM modelleri (KAPTAN_API_KEY)")

    a = ap.parse_args(argv)
    k = a.alt_komut
    pid = lambda: pod_bul(getattr(a, "pod", None), getattr(a, "proje", None))["id"]  # noqa: E731

    if k == "kurulum":
        kurulum()
    elif k == "doktor":
        return doktor()
    elif k == "hatirlat":
        return hatirlat()
    elif k == "cikis":
        TOKEN_DOSYASI.unlink(missing_ok=True)
        if a.hepsi:
            AYAR_DOSYASI.unlink(missing_ok=True)
        print("Çıkış yapıldı" + (", kayıtlı bilgiler silindi." if a.hepsi else "."))
    elif k == "giris":
        token(zorla_giris=True)
        print(f"Giriş tamam. Token önbellekte: {TOKEN_DOSYASI}")
    elif k == "zonlar":
        zs = veri(istek("/zones")); zs = zs.get("zones", zs) if isinstance(zs, dict) else zs
        yaz([{x: z.get(x) for x in ("zone_id", "display_name", "status", "user_deployable", "gpu_serving_mode", "default_storage_class")} for z in zs])
    elif k == "katalog":
        print(f"{'SKU':<14}{'aile':<6}{'vCPU':>5}{'RAM GiB':>9}{'disk GiB':>10}  {'MIG':<9}{'USD/saat':>10}  durum")
        for s in katalog(a.zone):
            if not s.get("sellable") and not a.hepsi:
                continue
            sh = s.get("shape") or {}
            durum = "ALINABILIR" if s.get("sellable") else "yok: " + ",".join(s.get("blocked_reasons") or [])
            print(f"{s['sku_code']:<14}{s.get('family',''):<6}{sh.get('vcpu',''):>5}{sh.get('memory_gib',''):>9}"
                  f"{sh.get('local_storage_gib',''):>10}  {str(sh.get('mig_profile') or '-'):<9}{'$' + format(s.get('hourly_price', 0), '.4f'):>10}  {durum}  [{s['zone_id']}]")
    elif k == "bekleme-listesi":
        yaz(veri(istek("/skus/waitlist", {"zone_id": zone(a.zone), "sku_code": a.sku, "quantity": 1}, "POST")))
    elif k == "projeler":
        yaz([{x: p.get(x) for x in ("id", "name", "status")} for p in projeler()])
    elif k == "proje-ac":
        d = veri(istek("/projects", {"name": a.ad, "zone_id": zone(a.zone)}, "POST"))
        yaz({x: d.get(x) for x in ("id", "name", "status")})
    elif k == "bakiye":
        yaz(bakiye_durumu())
    elif k == "podlar":
        yaz([{**{x: p.get(x) for x in ("name", "id", "status", "phase", "sku_code", "image")}, "saatlik_usd": p.get("hourly_cost")}
             for p in podlar(proje_id(a.proje))])
    elif k == "durum":
        p = veri(istek(f"/pods/{pid()}"))
        yaz({x: p.get(x) for x in ("name", "id", "status", "phase", "message", "reason", "sku_code", "mig_profile", "image", "zone_id",
                                   "pvc_id", "restart_count", "web_port", "sleep_mode", "hourly_cost", "access_base_url")})
    elif k == "pod-ac":
        yaz(pod_ac(a))
    elif k == "sablonlar":
        if a.goster:
            t = next((x for x in sablonlar() if x["slug"] == a.goster), None)
            if not t:
                raise KaptanHata(f"'{a.goster}' adlı şablon yok.")
            c = dict(t["config"])
            if c.get("files"):
                c["files"] = [{"path": f["path"], "content": f.get("content", "")[:1500]} for f in c["files"]]
            yaz({**t, "config": c})
            return 0
        etiket = {"CALISTI": "çalıştı", "CALISMADI": "ÇALIŞMADI", "BAGIMLI": "başka pod ister", "DENENMEDI": "denenmedi"}
        print(f"{'şablon':<22}{'kategori':<12}{'GPU':<9}{'port':>6}  {'hazır':>6}  {'test':<16}imaj")
        for t in sablonlar():
            ts, c = t.get("test", {}), t["config"]
            metin = f"{t['slug']} {t['ad']} {t.get('aciklama', '')} {t['image']}".lower()
            if (a.kategori and a.kategori.lower() not in t["kategori"].lower()) or (a.ara and a.ara.lower() not in metin):
                continue
            gpu = c.get("mig_profile") or ("tam" if c.get("gpu_type") == "full_gpu" else "-")
            port = c.get("web_port") or ((c.get("ports") or [{}])[0].get("containerPort") or "")
            hz = f"{ts['hazir_sn']}s" if ts.get("hazir_sn") else ""
            print(f"{t['slug']:<22}{t['kategori'][:11]:<12}{gpu:<9}{str(port):>6}  {hz:>6}  "
                  f"{etiket.get(ts.get('durum'), '?'):<16}{t['image']}")
    elif k == "sablon-ac":
        yaz(sablon_ac(a))
    elif k == "calistir":
        r = calistir(a.cmd, pid(), a.sure)
        print(r["stdout"] or "", end="")
        print(r["stderr"] or "", end="", file=sys.stderr)
        return r["exit_code"] or 0
    elif k == "arkaplan":
        print(arkaplan(a.isim, a.cmd, pid()))
    elif k == "izle" and (a.bekle or a.bitince_uyut):
        r = izle_bekle(a.isim, pid(), a.aralik, a.en_cok, a.bitince_uyut)
        yaz(r)
        return 0 if r["cikis_kodu"] == 0 else 1
    elif k == "izle":
        r = izle(a.isim, pid(), a.satir)
        print(r["log"], end="")
        print(f"\n[{'BİTTİ, çıkış kodu ' + str(r['cikis_kodu']) if r['bitti'] else 'sürüyor'}]", file=sys.stderr)
    elif k == "gonder":
        print(f"{gonder(a.yerel, a.uzak, pid())} bayt yüklendi → {a.uzak}")
    elif k == "al":
        print(f"{al(a.uzak, a.yerel, pid())} bayt indirildi → {a.yerel}")
    elif k == "loglar":
        d = veri(istek(f"/pods/{pid()}/logs?tail_lines={a.satir}"))
        print(d.get("logs", d) if isinstance(d, dict) else d)
    elif k == "olaylar":
        d = veri(istek(f"/pods/{pid()}/events"))
        d = d.get("events", d) if isinstance(d, dict) else d
        for e in d if isinstance(d, list) else [d]:
            print(f"{e.get('type','')}\t{e.get('reason','')}\t{e.get('message','')}" if isinstance(e, dict) else e)
    elif k in ("baslat", "durdur", "yeniden-baslat", "uyandir"):
        uc = {"baslat": "start", "durdur": "stop", "yeniden-baslat": "restart", "uyandir": "wakeup"}[k]
        veri(istek(f"/pods/{pid()}/{uc}", {}, "POST")); print("tamam")
    elif k == "uyut":
        veri(istek(f"/pods/{pid()}/sleep", {"wake_after_minutes": a.dakika} if a.dakika else {}, "POST")); print("uyutuldu")
    elif k == "dis-erisim":
        p = pod_bul(a.pod, a.proje)
        veri(istek(f"/pods/{p['id']}/expose", {"web_port": a.port}, "POST"))
        print(f"{p['name']} portu {a.port} relay'e açıldı. Uygulama 0.0.0.0'a bind olmalı. URL için: kaptan.py erisim --pod {p['name']}")
    elif k == "relay-duzelt":
        yaz(relay_duzelt(a))
    elif k == "erisim":
        p = pod_bul(a.pod, a.proje)
        tam = veri(istek(f"/pods/{p['id']}"))
        if not tam.get("ingress_host"):
            raise KaptanHata("Pod dışarı açık değil. Önce: kaptan.py dis-erisim PORT")
        alt_alan = tam["ingress_host"].split(".")[0]
        tok = veri(istek(f"/pods/{p['id']}/access-token/regenerate", {}, "POST")).get("api_token")
        dosya = AYAR_DOSYASI.parent / f"erisim-{p['name']}.url"
        dosya.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(dosya, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(f"https://kptnpods.isnet.net.tr/?kaptan_subdomain={alt_alan}&kaptan_token={tok}\n")
        print(f"Erişim URL'si {dosya} dosyasına yazıldı (token içerir, paylaşırken dikkat). "
              f"Alt yollar için: https://kptnpods.isnet.net.tr/<yol>?kaptan_subdomain={alt_alan}&kaptan_token=<token>. "
              "Eski token artık geçersiz.")
    elif k == "sil":
        if not a.evet:
            raise KaptanHata("Silme geri alınamaz. Emin isen --evet ekle.")
        p = pod_bul(a.pod, a.proje)
        q = "?delete_pvc=true" if a.volume_de else ""
        veri(istek(f"/pods/{p['id']}{q}", yontem="DELETE"))
        print(f"{p['name']} silindi" + ("; volume'ü de silindi" if a.volume_de else "; volume'ü (varsa) duruyor, `volumeler` ile gör"))
    elif k == "volumeler":
        d = veri(istek(f"/pvcs?tenant_id={proje_id(a.proje)}"))
        d = d.get("pvcs", d) if isinstance(d, dict) else d
        yaz([{x: v.get(x) for x in ("id", "name", "size", "status", "volume_type", "storage_class")} for v in d])
    elif k == "volume-ac":
        d = veri(istek("/pvcs", {"tenant_id": proje_id(a.proje), "name": a.ad, "size": a.boyut, "zone_id": zone(a.zone)}, "POST"))
        yaz({x: d.get(x) for x in ("id", "name", "size", "status")})
    elif k == "volume-sil":
        if not a.evet:
            raise KaptanHata("Volume silinince veri geri gelmez. Emin isen --evet ekle.")
        veri(istek(f"/pvcs/{a.id}", yontem="DELETE")); print("silindi")
    elif k in ("llm", "modeller"):
        return _llm(a)
    return 0


def _llm(a) -> int:
    anahtar = ayar("KAPTAN_API_KEY")
    if not anahtar:
        raise KaptanHata("KAPTAN_API_KEY yok. Panel → LLM Servisi → Anahtarlar sekmesinden oluştur, kaptan.env'e yaz.")
    taban_llm = taban() + "/inference/v1"
    h = {"Authorization": f"Bearer {anahtar}", "Content-Type": "application/json", "User-Agent": f"kaptan-cli/{SURUM}"}
    if a.alt_komut == "modeller":
        r = urllib.request.Request(taban_llm + "/models", headers=h)
        for m in json.load(urllib.request.urlopen(r, timeout=60)).get("data", []):
            print(m.get("id"))
        return 0
    metin = a.metin if a.metin is not None else sys.stdin.read()
    msj = ([{"role": "system", "content": a.sistem}] if a.sistem else []) + [{"role": "user", "content": metin}]
    g = {"model": a.model, "messages": msj, "max_tokens": a.max, "temperature": 0.3}
    if not a.dusun:
        # Qwen3 düşünürken bütçeyi tüketip content: null dönebilir.
        g["chat_template_kwargs"] = {"enable_thinking": False}
    r = urllib.request.Request(taban_llm + "/chat/completions", data=json.dumps(g).encode(), headers=h)
    try:
        d = json.load(urllib.request.urlopen(r, timeout=600))
    except urllib.error.HTTPError as e:
        raise KaptanHata(f"LLM HTTP {e.code}: {e.read()[:300].decode('utf8', 'ignore').replace(anahtar, '***')}") from None
    c = d["choices"][0]
    icerik = (c["message"].get("content") or "").strip()
    if not icerik:
        raise KaptanHata(f"Boş cevap (finish_reason={c.get('finish_reason')}). --max'ı artır ya da --dusun'u kaldır.")
    print(icerik)
    return 0


if __name__ == "__main__":
    for akis in (sys.stdout, sys.stderr):
        # Windows'ta pipe'a yazarken cp1252 kullanılır; Türkçe karakter ve ✔ çökertmesin.
        if (getattr(akis, "encoding", "") or "").lower().replace("-", "") != "utf8" and hasattr(akis, "reconfigure"):
            akis.reconfigure(encoding="utf-8", errors="replace")
    try:
        sys.exit(main())
    except KaptanHata as e:
        print(f"HATA: {e}", file=sys.stderr)
        sys.exit(2)
    except KeyboardInterrupt:
        sys.exit(130)
