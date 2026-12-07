"""Çevrimdışı testler: Kaptan API'si taklit edilir, ağa çıkılmaz.

    python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "kaptan" / "scripts"))
import kaptan as K  # noqa: E402

KATALOG = {"zones": [{"zone_id": "isnet-tr1"}], "skus": [
    {"sku_code": "cpu.std-1", "zone_id": "isnet-tr1", "family": "cpu", "sellable": True, "blocked_reasons": [],
     "hourly_price": 0.0056, "shape": {"vcpu": 1, "memory_gib": 1, "local_storage_gib": 30, "mig_profile": None}},
    {"sku_code": "h200-4g71", "zone_id": "isnet-tr1", "family": "mig", "sellable": False, "blocked_reasons": ["sold_out"],
     "hourly_price": 4.7, "shape": {"vcpu": 32, "memory_gib": 544, "local_storage_gib": 84, "mig_profile": "4g.71gb"}},
]}


class SahteAPI:
    """Yol → cevap eşlemesi; gönderilen istekleri kaydeder."""

    def __init__(self, ek: dict | None = None):
        self.istekler: list[tuple[str, str | None, object]] = []
        self.cevaplar = {
            ("GET", "/projects"): (200, {"data": [{"id": "p1", "name": "deneme"}]}),
            ("GET", "/zones"): (200, {"data": {"zones": [{"zone_id": "isnet-tr1", "status": "online", "user_deployable": True}]}}),
            ("GET", "/skus/catalog?zone_id=isnet-tr1"): (200, {"data": KATALOG}),
            ("GET", "/pods?tenant_id=p1"): (200, {"data": [{"id": "x1", "name": "eski", "ingress_auth_token": "GIZLI"}]}),
            ("POST", "/pods"): (200, {"data": {"id": "y1", "name": "yeni", "status": "pending"}}),
            ("GET", "/pods/y1"): (200, {"data": {"id": "y1", "phase": "Running", "status": "running", "pvc_id": None}}),
        }
        self.cevaplar.update(ek or {})

    def __call__(self, yol, tok=None, veri=None, yontem=None, sure=90, tekrar=True):
        y = yontem or ("POST" if veri is not None else "GET")
        self.istekler.append((y, yol, veri))
        return self.cevaplar.get((y, yol), (404, {"error": f"tanımsız: {y} {yol}"}))


class Temel(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = mock.patch.dict(os.environ, {"XDG_CACHE_HOME": self.tmp.name, "KAPTAN_USERNAME": "",
                                                "KAPTAN_PASSWORD": "", "KAPTAN_PROJE": "", "KAPTAN_POD": "", "KAPTAN_ZONE": ""})
        self.env.start()
        self.yamalar = [mock.patch.object(K, "token", return_value="tok"),
                        mock.patch.object(K, "AYAR_DOSYASI", Path(self.tmp.name) / "kaptan.env"),
                        mock.patch.object(Path, "cwd", return_value=Path(self.tmp.name))]
        for y in self.yamalar:
            y.start()

    def tearDown(self):
        for y in self.yamalar:
            y.stop()
        self.env.stop()
        self.tmp.cleanup()

    def calistir(self, *argv, api=None):
        api = api or SahteAPI()
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(K, "_istek", api), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                kod = K.main(list(argv))
            except K.KaptanHata as e:
                return 2, out.getvalue(), str(e), api
        return kod, out.getvalue(), err.getvalue(), api


class PodAcTest(Temel):
    def test_sku_govdeye_girer(self):
        kod, out, _, api = self.calistir("pod-ac", "--ad", "yeni", "--sku", "cpu.std-1", "--imaj", "python:3.11-slim",
                                         "--acik-tut", "--internet", "--bekleme", "0")
        self.assertEqual(kod, 0)
        govde = next(v for y, p, v in api.istekler if (y, p) == ("POST", "/pods"))
        self.assertEqual(govde["sku_code"], "cpu.std-1")
        self.assertEqual(govde["zone_id"], "isnet-tr1")
        self.assertEqual(govde["tenant_id"], "p1")
        self.assertEqual(govde["command"], ["sh", "-c", "sleep infinity"])
        self.assertTrue(govde["allow_internet_egress"])

    def test_tukenen_sku_reddedilir_ve_alternatif_onerilir(self):
        kod, _, hata, api = self.calistir("pod-ac", "--ad", "yeni", "--sku", "h200-4g71", "--imaj", "x")
        self.assertEqual(kod, 2)
        self.assertIn("sold_out", hata)
        self.assertIn("cpu.std-1", hata)
        self.assertNotIn(("POST", "/pods"), [(y, p) for y, p, _ in api.istekler])

    def test_bilinmeyen_sku(self):
        kod, _, hata, _ = self.calistir("pod-ac", "--ad", "yeni", "--sku", "yok-boyle", "--imaj", "x")
        self.assertEqual(kod, 2)
        self.assertIn("yok", hata)

    def test_gecersiz_ad(self):
        for ad in ("X", "ab", "-kotu", "Buyuk"):
            kod, _, hata, _ = self.calistir("pod-ac", f"--ad={ad}", "--sku", "cpu.std-1", "--imaj", "x")
            self.assertEqual(kod, 2, ad)

    def test_ayni_ad_reddedilir(self):
        kod, _, hata, _ = self.calistir("pod-ac", "--ad", "eski", "--sku", "cpu.std-1", "--imaj", "x")
        self.assertIn("zaten var", hata)

    def test_kota_dolunca_volume_uyarisi(self):
        kod, out, _, _ = self.calistir("pod-ac", "--ad", "yeni", "--sku", "cpu.std-1", "--imaj", "x", "--volume", "5", "--bekleme", "0")
        self.assertEqual(kod, 0)
        self.assertIn("UYARI_VOLUME_YOK", out)

    def test_volume_boyutu_birimlenir(self):
        _, out, _, _ = self.calistir("pod-ac", "--ad", "yeni", "--sku", "cpu.std-1", "--imaj", "x", "--volume", "20", "--kuru")
        self.assertEqual(json.loads(out)["govde"]["storage"]["size"], "20Gi")


class ParaBirimiTest(Temel):
    def test_katalog_usd_gosterir(self):
        api = SahteAPI({("GET", "/skus/catalog"): (200, {"data": KATALOG})})
        _, out, _, _ = self.calistir("katalog", api=api)
        self.assertIn("USD/saat", out)
        self.assertIn("$0.0056", out)
        self.assertNotIn("₺", out)

    def test_bakiye_usd_alan_adlari(self):
        api = SahteAPI({("GET", "/billing/balance"): (200, {"data": {"credit_balance": 12.5, "estimated_hourly_cost": 1.2}})})
        _, out, _, _ = self.calistir("bakiye", api=api)
        self.assertEqual(json.loads(out)["bakiye_usd"], 12.5)

    def test_skill_metninde_tl_fiyat_yok(self):
        kok = Path(__file__).resolve().parents[1]
        for f in list((kok / "skills").rglob("*.md")) + list((kok / "docs").rglob("*.md")) + [kok / "README.md"]:
            for satir in f.read_text(encoding="utf-8").splitlines():
                if "₺" in satir:
                    self.assertIn("₺ yazma", satir, f"{f.name}: {satir}")


class GuvenlikTest(Temel):
    def test_podlar_token_basmaz(self):
        _, out, _, _ = self.calistir("podlar")
        self.assertNotIn("GIZLI", out)

    def test_temizle_maskeler(self):
        t = K.temizle({"api_token": "a", "ic": {"password": "b", "ad": "c"}, "liste": [{"secret_key": "d"}]})
        self.assertEqual(t, {"api_token": "***", "ic": {"password": "***", "ad": "c"}, "liste": [{"secret_key": "***"}]})

    def test_sil_onaysiz_calismaz(self):
        kod, _, hata, api = self.calistir("sil", "--pod", "eski")
        self.assertEqual(kod, 2)
        self.assertNotIn("DELETE", [y for y, _, _ in api.istekler])

    def test_exec_yeniden_gonderilmez_ve_timeout_sinirlanir(self):
        api = SahteAPI({("POST", "/pods/x1/exec"): (200, {"data": {"stdout": "ok\n", "stderr": "", "exit_code": 0}})})
        cagri = {}

        def kaydet(yol, tok=None, veri=None, yontem=None, sure=90, tekrar=True):
            if yol.endswith("/exec"):
                cagri.update(tekrar=tekrar, timeout=veri["timeout"])
            return api(yol, tok, veri, yontem, sure, tekrar)
        kod, out, _, _ = self.calistir("calistir", "--pod", "eski", "--sure", "9999", "echo ok", api=kaydet)
        self.assertEqual(out, "ok\n")
        self.assertFalse(cagri["tekrar"])
        self.assertEqual(cagri["timeout"], 300)


class AyarTest(Temel):
    def test_oncelik_ortam_sonra_cwd_sonra_dosya(self):
        K.AYAR_DOSYASI.write_text("KAPTAN_PROJE=dosyadan\n")
        self.assertEqual(K.ayar("KAPTAN_PROJE"), "dosyadan")
        (Path(self.tmp.name) / ".env").write_text("export KAPTAN_PROJE='cwd'\n")
        self.assertEqual(K.ayar("KAPTAN_PROJE"), "cwd")
        with mock.patch.dict(os.environ, {"KAPTAN_PROJE": "ortam"}):
            self.assertEqual(K.ayar("KAPTAN_PROJE"), "ortam")

    def test_parolada_esittir_ve_diyez_korunur(self):
        K.AYAR_DOSYASI.write_text("KAPTAN_PASSWORD=a=b#c\n")
        self.assertEqual(K.ayar("KAPTAN_PASSWORD"), "a=b#c")

    def test_ayar_yaz_600_ve_korur(self):
        K._ayar_yaz({"KAPTAN_USERNAME": "u"})
        K._ayar_yaz({"KAPTAN_PROJE": "p"})
        d = K._dosya_oku(K.AYAR_DOSYASI)
        self.assertEqual(d, {"KAPTAN_USERNAME": "u", "KAPTAN_PROJE": "p"})
        if os.name == "posix":
            self.assertEqual(K.AYAR_DOSYASI.stat().st_mode & 0o777, 0o600)

    def test_kurulum_terminal_disinda_reddeder(self):
        with mock.patch.object(sys.stdin, "isatty", return_value=False):
            with self.assertRaises(K.KaptanHata):
                K.kurulum()


class GirisTest(unittest.TestCase):
    def test_429_tekrar_denenmez(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(K, "TOKEN_DOSYASI", Path(d) / "t.json"), \
                mock.patch.dict(os.environ, {"KAPTAN_USERNAME": "u", "KAPTAN_PASSWORD": "p"}), \
                mock.patch.object(K, "_istek", return_value=(429, {"error": "cok"})) as m:
            with self.assertRaises(K.KaptanHata):
                K.token()
            self.assertEqual(m.call_count, 1)

    def test_token_onbellekten_okunur(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(K, "TOKEN_DOSYASI", Path(d) / "t.json"), \
                mock.patch.object(K, "_istek") as m:
            K._token_kaydet({"access_token": "abc", "refresh_token": "r", "expires_in": 900})
            self.assertEqual(K.token(), "abc")
            m.assert_not_called()


if __name__ == "__main__":
    unittest.main()
