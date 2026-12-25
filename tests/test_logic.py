"""
InkScribe Pro - Mantık ve Algoritma Birim Testleri
Bu testler GUI veya fiziksel tablet donanımı gerektirmeden saf Python ortamında çalışır.
Tüm testler gerçek üretim kodu fonksiyonlarını ve sınıflarını (Gemini API mock, NotebookManager I/O, Jest algoritmaları) doğrudan sınar.
"""

import unittest
import time
import os
import sys
import io
import tempfile
import json
from collections import namedtuple
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError
from PIL import Image

# Repo kök dizinini sys.path'e ekle
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from src.gestures import (
    karalama_jesti_mi,
    dikey_cizgi_jesti_mi,
    enter_kancasi_jesti_mi,
    sagdan_sola_cizgi_jesti_mi,
    soldan_saga_cizgi_jesti_mi
)
from src.filter import TitremeFiltresi
from src.engine import gemini_metin_ayristir, GeminiVisionRecognizer
from src.storage import metin_ekleme_bicimlendir, NotebookManager
from src.config import ConfigManager
from src.ui import ArkaPlanNotDonusturucu
from PIL import ImageDraw

Point = namedtuple("Point", ["x", "y"])


class TestInkScribeMantik(unittest.TestCase):

    def test_karalama_jesti_gercek_karalamayi_yakalar(self):
        """Aynı dar alanda ileri-geri 6+ kez karalama yapıldığında True dönmeli."""
        noktalar = []
        x = 100
        direction = 1
        for _ in range(8):
            for _ in range(3):
                x += direction * 12
                noktalar.append(Point(x, 100))
            direction *= -1

        self.assertTrue(karalama_jesti_mi(noktalar))

    def test_bitisik_el_yazisi_karalama_sayilmaz(self):
        """Soldan sağa ilerleyen 'mmm' veya 'minimum' gibi bitişik yazılar karalama sanılmamalı."""
        noktalar = []
        x = 100
        for i in range(20):
            x += 15
            y = 100 + (10 if i % 2 == 0 else -10)
            noktalar.append(Point(x, y))

        self.assertFalse(karalama_jesti_mi(noktalar))

    def test_dikey_cizgi_enter_algilama(self):
        """Hızlı ve dik hareket Enter olmalı, yavaş veya eğik olanlar elenmeli."""
        noktalar_enter = [Point(100, 50), Point(102, 80), Point(103, 110), Point(105, 150), Point(108, 200)]
        self.assertTrue(dikey_cizgi_jesti_mi(noktalar_enter, 0.20))

        # Yavaş çizgi (0.65s üzeri elenmeli)
        self.assertFalse(dikey_cizgi_jesti_mi(noktalar_enter, 0.75))

        # Eğik çizgi
        noktalar_egik = [Point(100, 50), Point(120, 80), Point(140, 110), Point(160, 150), Point(180, 200)]
        self.assertFalse(dikey_cizgi_jesti_mi(noktalar_egik, 0.20))

    def test_enter_kancasi_algilama(self):
        """Aşağı inip sola dönen L (↵) hareketi Enter olarak başarıyla tanınmalı."""
        # ↵ hareketi: (100, 50) -> aşağı iniş -> (105, 160) -> sola dönüş -> (40, 158)
        noktalar_kanca = [
            Point(100, 50),
            Point(101, 80),
            Point(102, 110),
            Point(103, 140),
            Point(105, 160),
            Point(85, 161),
            Point(65, 160),
            Point(40, 158)
        ]
        self.assertTrue(enter_kancasi_jesti_mi(noktalar_kanca, 0.35))

        # 'L' harfi gibi sağa dönen hareket elenmeli
        noktalar_sag_l = [
            Point(100, 50),
            Point(101, 80),
            Point(102, 110),
            Point(103, 140),
            Point(105, 160),
            Point(125, 161),
            Point(155, 160)
        ]
        self.assertFalse(enter_kancasi_jesti_mi(noktalar_sag_l, 0.35))

        # Sola dönüşü olmayan sadece dikey çizgi elenmeli (kanca olamaz)
        noktalar_duz = [Point(100, 50), Point(101, 80), Point(102, 110), Point(103, 150)]
        self.assertFalse(enter_kancasi_jesti_mi(noktalar_duz, 0.20))

        # 'S' harfi (sağa kıvrılıp sonra sola dönen kıvrımlı hareket) elenmeli (Anti-S koruması)
        noktalar_s = [
            Point(100, 50), Point(80, 55), Point(75, 70),
            Point(95, 95), Point(115, 115), Point(90, 140), Point(60, 155)
        ]
        self.assertFalse(enter_kancasi_jesti_mi(noktalar_s, 0.35))

    def test_sagdan_sola_cizgi_geri_al(self):
        """Sağdan sola yatay çizgi (←) Geri Al jesti olarak başarıyla tanınmalı."""
        noktalar_geri_al = [Point(200, 100), Point(160, 101), Point(120, 99), Point(80, 102), Point(40, 100)]
        self.assertTrue(sagdan_sola_cizgi_jesti_mi(noktalar_geri_al, 0.25))

        # Soldan sağa çizgi elenmeli
        noktalar_ileri = [Point(40, 100), Point(80, 101), Point(120, 99), Point(160, 102), Point(200, 100)]
        self.assertFalse(sagdan_sola_cizgi_jesti_mi(noktalar_ileri, 0.25))

        # Dikey çizgi elenmeli
        noktalar_dikey = [Point(100, 40), Point(101, 80), Point(99, 120), Point(100, 160)]
        self.assertFalse(sagdan_sola_cizgi_jesti_mi(noktalar_dikey, 0.25))

    def test_soldan_saga_cizgi_tab(self):
        """Soldan sağa yatay çizgi (→) Tab jesti olarak başarıyla tanınmalı."""
        noktalar_tab = [Point(40, 100), Point(80, 101), Point(120, 99), Point(160, 102), Point(200, 100)]
        self.assertTrue(soldan_saga_cizgi_jesti_mi(noktalar_tab, 0.25))

        # Sağdan sola çizgi elenmeli (Geri al, Tab değil)
        noktalar_geri = [Point(200, 100), Point(160, 101), Point(120, 99), Point(80, 102), Point(40, 100)]
        self.assertFalse(soldan_saga_cizgi_jesti_mi(noktalar_geri, 0.25))

        # Dikey çizgi elenmeli
        noktalar_dikey = [Point(100, 40), Point(101, 80), Point(99, 120), Point(100, 160)]
        self.assertFalse(soldan_saga_cizgi_jesti_mi(noktalar_dikey, 0.25))

    def test_gestures_bos_veya_yetersiz_noktada_guvenli(self):
        """Boş veya 1-2 noktalı jest girdileri exception fırlatmadan False dönmeli."""
        self.assertFalse(karalama_jesti_mi([]))
        self.assertFalse(karalama_jesti_mi([Point(10, 10)]))
        self.assertFalse(karalama_jesti_mi([Point(10, 10), Point(20, 20)]))

        self.assertFalse(dikey_cizgi_jesti_mi([], 0.1))
        self.assertFalse(dikey_cizgi_jesti_mi([Point(10, 10)], 0.1))

    def test_gemini_cok_parcali_yanit_ayristirma(self):
        """Thinking part veya çoklu parça içeren yanıtlarda KeyError vermeden metni çıkarmalı."""
        candidate = {
            'content': {
                'parts': [
                    {'thought': 'Görsel analiz ediliyor...'},
                    {'text': 'Merhaba Dünya'}
                ]
            }
        }
        sonuc = gemini_metin_ayristir(candidate)
        self.assertEqual(sonuc, "Merhaba Dünya")

    def test_gemini_markdown_kod_bloklarini_temizler(self):
        """```...``` ile sarılmış yanıtları saf metne dönüştürmeli."""
        candidate = {
            'content': {
                'parts': [{'text': '```\nToplantı saat 14:00\n```'}]
            }
        }
        sonuc = gemini_metin_ayristir(candidate)
        self.assertEqual(sonuc, "Toplantı saat 14:00")

    def test_gemini_geveze_bulunamadi_cumlelerini_filtreler(self):
        """'Görüntüde herhangi bir el yazısı bulunamadı' gibi yanıtları None yapmalı ama gerçek 'Görüntüleme...' cümlelerini korumalı."""
        candidate_geveze = {
            'content': {'parts': [{'text': 'Görüntüde herhangi bir el yazısı bulunamadı.'}]}
        }
        self.assertIsNone(gemini_metin_ayristir(candidate_geveze))

        candidate_gercek = {
            'content': {'parts': [{'text': 'Görüntü işleme dersi notları'}]}
        }
        self.assertEqual(gemini_metin_ayristir(candidate_gercek), "Görüntü işleme dersi notları")

    def test_yapilacaklar_defteri_kutu_ekler(self):
        """Yapılacaklar defterine yazılan metinlerin başına [ ] eklenmeli."""
        sonuc = metin_ekleme_bicimlendir("Sütü al", "Yapılacaklar", 5)
        self.assertTrue(sonuc.strip().startswith("[ ] Sütü al"))

    def test_noktalama_isaretleri_bosluksuz_eklenir(self):
        """Nokta, virgül gibi işaretlerin önüne fazladan boşluk eklenmemeli."""
        sonuc_nokta = metin_ekleme_bicimlendir(".", "Genel", 5)
        self.assertEqual(sonuc_nokta, ".")

        sonuc_kelime = metin_ekleme_bicimlendir("elma", "Genel", 5)
        self.assertEqual(sonuc_kelime, " elma")

    @patch("urllib.request.urlopen")
    def test_gemini_vision_404_model_otomatik_yedek_modele_gecer(self, mock_urlopen):
        """HTTP 404 (model emekli) durumunda GeminiVisionRecognizer sıradaki yedek modele geçmeli ve config'i güncellemeli."""
        recognizer = GeminiVisionRecognizer()
        img = Image.new("RGB", (100, 100), "white")

        config_mgr = MagicMock()
        config_mgr.gemini_api_key = "TEST_KEY"
        config_mgr.ai_modu_aktif = True
        config_mgr.gemini_model = "gemini-3.5-flash"
        config_mgr.model_adaylari = ["gemini-3.5-flash", "gemini-flash-latest"]
        config_mgr.thinking_desteklemeyenler = set()
        config_mgr.gemini_timeout = 5.0
        config_mgr.gemini_toplam_butce = 8.0

        resp_basarili = MagicMock()
        resp_basarili.read.return_value = json.dumps({
            "candidates": [{"content": {"parts": [{"text": "Sınav Notları"}]}}]
        }).encode("utf-8")
        resp_basarili.__enter__.return_value = resp_basarili

        # İlk çağrı 404, ikinci çağrı başarılı
        err_404 = HTTPError("url", 404, "Not Found", {}, io.BytesIO(b'{"error": "model retired"}'))
        mock_urlopen.side_effect = [err_404, resp_basarili]

        metin = recognizer.tani(img, config_mgr)

        self.assertEqual(metin, "Sınav Notları")
        self.assertEqual(config_mgr.gemini_model, "gemini-flash-latest")
        config_mgr.kaydet.assert_called()

    @patch("urllib.request.urlopen")
    def test_gemini_vision_thinking_config_desteklenmeyince_parametresiz_tekrar_dener(self, mock_urlopen):
        """Model thinkingConfig desteklemediğinde 400 hatası yakalanıp parametresiz yeniden denenmeli."""
        recognizer = GeminiVisionRecognizer()
        img = Image.new("RGB", (100, 100), "white")

        config_mgr = MagicMock()
        config_mgr.gemini_api_key = "TEST_KEY"
        config_mgr.ai_modu_aktif = True
        config_mgr.gemini_model = "gemini-3.5-flash"
        config_mgr.model_adaylari = ["gemini-3.5-flash"]
        config_mgr.thinking_desteklemeyenler = set()
        config_mgr.gemini_timeout = 5.0
        config_mgr.gemini_toplam_butce = 8.0

        resp_basarili = MagicMock()
        resp_basarili.read.return_value = json.dumps({
            "candidates": [{"content": {"parts": [{"text": "Fizik Dersi"}]}}]
        }).encode("utf-8")
        resp_basarili.__enter__.return_value = resp_basarili

        err_thinking = HTTPError("url", 400, "Bad Request", {}, io.BytesIO(b'{"error": "thinkingConfig is not supported for this model"}'))
        mock_urlopen.side_effect = [err_thinking, resp_basarili]

        metin = recognizer.tani(img, config_mgr)

        self.assertEqual(metin, "Fizik Dersi")
        self.assertIn("gemini-3.5-flash", config_mgr.thinking_desteklemeyenler)
        config_mgr.kaydet.assert_called()

    @patch("urllib.request.urlopen")
    def test_gemini_vision_gecersiz_api_anahtari_400_model_ayarini_bozmaz(self, mock_urlopen):
        """Geçersiz API anahtarı gibi thinking ile ilgisiz HTTP 400 hataları modeli önbelleğe almamalı ve tekrar denememeli."""
        recognizer = GeminiVisionRecognizer()
        img = Image.new("RGB", (100, 100), "white")

        config_mgr = MagicMock()
        config_mgr.gemini_api_key = "INVALID_KEY"
        config_mgr.ai_modu_aktif = True
        config_mgr.ai_onay_verildi = True
        config_mgr.gemini_model = "gemini-3.5-flash-lite"
        config_mgr.model_adaylari = ["gemini-3.5-flash-lite", "gemini-3-flash-preview"]
        config_mgr.thinking_desteklemeyenler = set()
        config_mgr.gemini_timeout = 5.0
        config_mgr.gemini_toplam_butce = 8.0

        err_key = HTTPError("url", 400, "Bad Request", {}, io.BytesIO(b'{"error": {"message": "API key not valid. Please pass a valid API key."}}'))
        mock_urlopen.side_effect = [err_key]

        metin = recognizer.tani(img, config_mgr)

        self.assertIsNone(metin)
        self.assertEqual(config_mgr.thinking_desteklemeyenler, set())
        config_mgr.kaydet.assert_not_called()
        self.assertEqual(mock_urlopen.call_count, 1)

    @patch("urllib.request.urlopen")
    def test_gemini_vision_429_kota_asimi_yedek_modele_gecer(self, mock_urlopen):
        """HTTP 429 kota aşımında sıradaki model adayına geçilmeli."""
        recognizer = GeminiVisionRecognizer()
        img = Image.new("RGB", (100, 100), "white")

        config_mgr = MagicMock()
        config_mgr.gemini_api_key = "TEST_KEY"
        config_mgr.ai_modu_aktif = True
        config_mgr.gemini_model = "gemini-3.5-flash"
        config_mgr.model_adaylari = ["gemini-3.5-flash", "gemini-flash-latest"]
        config_mgr.thinking_desteklemeyenler = set()
        config_mgr.gemini_timeout = 5.0
        config_mgr.gemini_toplam_butce = 8.0

        resp_basarili = MagicMock()
        resp_basarili.read.return_value = json.dumps({
            "candidates": [{"content": {"parts": [{"text": "Kota Sonrası Not"}]}}]
        }).encode("utf-8")
        resp_basarili.__enter__.return_value = resp_basarili

        err_429 = HTTPError("url", 429, "Too Many Requests", {}, io.BytesIO(b'{"error": "Rate limit exceeded"}'))
        mock_urlopen.side_effect = [err_429, resp_basarili]

        metin = recognizer.tani(img, config_mgr)

        self.assertEqual(metin, "Kota Sonrası Not")

    @patch("urllib.request.urlopen")
    def test_gemini_vision_toplam_sure_butcesi_asimi(self, mock_urlopen):
        """Toplam süre bütçesi aşıldığında diğer modeller denenmeden yerel motora aktarılmalı."""
        recognizer = GeminiVisionRecognizer()
        img = Image.new("RGB", (100, 100), "white")

        config_mgr = MagicMock()
        config_mgr.gemini_api_key = "TEST_KEY"
        config_mgr.ai_modu_aktif = True
        config_mgr.gemini_model = "gemini-3.5-flash"
        config_mgr.model_adaylari = ["gemini-3.5-flash", "gemini-flash-latest"]
        config_mgr.thinking_desteklemeyenler = set()
        config_mgr.gemini_timeout = 5.0
        config_mgr.gemini_toplam_butce = 0.005  # Çok kısa bütçe

        def _yavas_hata(*args, **kwargs):
            time.sleep(0.01)
            raise HTTPError("url", 503, "Service Unavailable", {}, io.BytesIO(b'503'))

        mock_urlopen.side_effect = _yavas_hata

        metin = recognizer.tani(img, config_mgr)
        self.assertIsNone(metin)
        # Bütçe dolduğu için ikinci model çağrılmamalı (call_count == 1)
        self.assertEqual(mock_urlopen.call_count, 1)

    def test_notebook_manager_metin_kaydet_dosyaya_formatli_yazar(self):
        """NotebookManager metinleri dosyaya zaman damgası ve defter kurallarıyla kaydetmeli."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            nb = NotebookManager(app_dir=tmp_dir)

            # 1. Genel Deftere Yazma
            nb.metin_kaydet("İlk Toplantı Notu")
            with open(nb.aktif_defter_dosyasi, "r", encoding="utf-8") as f:
                icerik = f.read()
            self.assertIn("# InkScribe Pro - Genel", icerik)
            self.assertIn("İlk Toplantı Notu", icerik)

            # 2. Yapılacaklar Defterine Yazma (ve aynı satırda birleştirme)
            nb.defter_sec(2)
            self.assertEqual(nb.aktif_defter_adi, "Yapılacaklar")
            nb.metin_kaydet("Ekmek al")
            with open(nb.aktif_defter_dosyasi, "r", encoding="utf-8") as f:
                icerik_todo = f.read()
            self.assertIn("[ ] Ekmek al", icerik_todo)

            # Devamında yazılan kelime yeni madde açmamalı, aynı maddeye eklenmeli
            nb.metin_kaydet("ve süt")
            with open(nb.aktif_defter_dosyasi, "r", encoding="utf-8") as f:
                icerik_todo2 = f.read()
            self.assertIn("[ ] Ekmek al ve süt", icerik_todo2)

            # Enter kancası veya butonu ile yeni satır eklenince yeni madde açılmalı
            nb.yeni_satir_ekle()
            nb.metin_kaydet("Yumurta")
            with open(nb.aktif_defter_dosyasi, "r", encoding="utf-8") as f:
                icerik_todo3 = f.read()
            self.assertIn("[ ] Yumurta", icerik_todo3)

            # 3. Dosyaların defterler/ alt klasöründe tutulduğunu doğrula
            self.assertTrue(os.path.isdir(nb.defterler_dizini))
            self.assertEqual(os.path.dirname(nb.aktif_defter_dosyasi), nb.defterler_dizini)

    def test_config_manager_kullanici_modelini_ezmez(self):
        """ConfigManager kullanıcının seçtiği modeli yüklerken sessizce ezmemeli; varsayılanlar 2.5-flash ailesi olmalı."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            cfg_default = ConfigManager(app_dir=tmp_dir)
            self.assertEqual(cfg_default.gemini_model, "gemini-2.5-flash-lite")

            cfg_path = os.path.join(tmp_dir, "config.json")
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump({"gemini_model": "gemini-2.5-flash", "gemini_api_key": "TEST_KEY"}, f)

            cfg = ConfigManager(app_dir=tmp_dir)
            self.assertEqual(cfg.gemini_model, "gemini-2.5-flash")
            self.assertEqual(cfg.gemini_api_key, "TEST_KEY")

    @patch("urllib.request.urlopen")
    def test_gemini_modelleri_listele_filtreleme_ve_siralama(self, mock_urlopen):
        """modelleri_listele yalnızca generateContent destekleyen görsel/metin modellerini flash öncelikli döndürmeli."""
        resp = MagicMock()
        resp.read.return_value = json.dumps({
            "models": [
                {"name": "models/text-embedding-004", "supportedGenerationMethods": ["embedContent"]},
                {"name": "models/gemini-2.5-pro", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-2.5-flash-lite", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/imagen-3.0-generate", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-2.5-flash", "supportedGenerationMethods": ["generateContent"]},
            ]
        }).encode("utf-8")
        resp.__enter__.return_value = resp
        mock_urlopen.return_value = resp

        ok, modeller, hata = GeminiVisionRecognizer.modelleri_listele("VALID_KEY")
        self.assertTrue(ok)
        self.assertEqual(hata, "")
        self.assertEqual(modeller, ["gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-2.5-pro"])

    def test_config_manager_dinamik_model_listesi_ve_timeout(self):
        """Kullanıcı config.json dosyasından özel model listesi ve timeout okuyabilmeli."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            cfg_path = os.path.join(tmp_dir, "config.json")
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump({
                    "gemini_model": "custom-model-pro",
                    "model_adaylari": ["custom-model-pro", "gemini-3.5-flash"],
                    "gemini_timeout": 6.5,
                    "gemini_toplam_butce": 10.0
                }, f)

            cfg = ConfigManager(app_dir=tmp_dir)
            self.assertEqual(cfg.gemini_model, "custom-model-pro")
            self.assertEqual(cfg.model_adaylari, ["custom-model-pro", "gemini-3.5-flash"])
            self.assertEqual(cfg.gemini_timeout, 6.5)
            self.assertEqual(cfg.gemini_toplam_butce, 10.0)

    def test_gemini_no_text_ve_cumle_icindeki_yazi_yok_ayristirma(self):
        """'NO_TEXT' yanıtı None dönmeli; ancak 'Ödevde yazı yoksa not düş' gibi meşru el yazıları filtrelenmemeli."""
        # 1. NO_TEXT yanıtı
        cand_no_text = {'content': {'parts': [{'text': 'NO_TEXT'}]}}
        self.assertIsNone(gemini_metin_ayristir(cand_no_text))

        cand_quotes = {'content': {'parts': [{'text': '"NO_TEXT"'}]}}
        self.assertIsNone(gemini_metin_ayristir(cand_quotes))

        # 2. Cümle içinde 'yazı yok' geçen meşru Türkçe el yazısı
        cand_cumle = {'content': {'parts': [{'text': 'Ödevde yazı yoksa not düş'}]}}
        self.assertEqual(gemini_metin_ayristir(cand_cumle), "Ödevde yazı yoksa not düş")

    def test_notebook_manager_ayni_gun_yeniden_baslatmada_cift_tarih_yazmaz(self):
        """Uygulama aynı gün içinde tekrar başlatıldığında deftere mükerrer tarih başlığı atılmamalı."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            # 1. İlk oturum
            nb1 = NotebookManager(app_dir=tmp_dir)
            nb1.metin_kaydet("Sabah Notu")

            # 2. İkinci oturum (aynı gün yeniden başlama)
            nb2 = NotebookManager(app_dir=tmp_dir)
            nb2.metin_kaydet("Öğleden Sonra Notu")

            with open(nb1.aktif_defter_dosyasi, "r", encoding="utf-8") as f:
                icerik = f.read()

            tarih_str = time.strftime("%d.%m.%Y")
            ayrac = f"--- {tarih_str} ---"
            # Ayraç metinde tam olarak 1 kez geçmeli!
            self.assertEqual(icerik.count(ayrac), 1)
            self.assertIn("Sabah Notu", icerik)
            self.assertIn("Öğleden Sonra Notu", icerik)

    def test_config_manager_notes_dir_yonetimi(self):
        """ConfigManager notes_dir ayarını doğru yüklemeli ve varsayılan olarak app_dir kullanmalı."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            cfg = ConfigManager(app_dir=tmp_dir)
            self.assertEqual(cfg.notes_dir, tmp_dir)

            custom_notes = os.path.join(tmp_dir, "OzelNotlar")
            cfg.notes_dir = custom_notes
            cfg.kaydet()

            cfg2 = ConfigManager(app_dir=tmp_dir)
            self.assertEqual(cfg2.notes_dir, custom_notes)


    def test_madde_isareti_ve_sayi_bosluk_kurali(self):
        """'1.5 litre süt' veya '-5 derece' madde sanılmamalı; '•Merhaba', '*Not', '1. Toplantı' ve '- Not' madde olmalı."""
        self.assertEqual(metin_ekleme_bicimlendir("1.5 litre süt", "Genel", 5), " 1.5 litre süt")
        self.assertEqual(metin_ekleme_bicimlendir("-5 derece", "Genel", 5), " -5 derece")
        self.assertEqual(metin_ekleme_bicimlendir("1. Toplantı", "Genel", 5), "\n1. Toplantı")
        self.assertEqual(metin_ekleme_bicimlendir("- Önemli Not", "Genel", 5), "\n- Önemli Not")
        self.assertEqual(metin_ekleme_bicimlendir("•e Merhaba", "Genel", 5), "\n•e Merhaba")
        self.assertEqual(metin_ekleme_bicimlendir("•Merhaba", "Genel", 5), "\n•Merhaba")
        self.assertEqual(metin_ekleme_bicimlendir("*Not", "Genel", 5), "\n*Not")

    def test_gemini_no_text_noktalama_isaretlerini_temizler(self):
        """'NO_TEXT.' veya 'NO_TEXT!' gibi sonuna noktalama gelen yanıtlar da None olarak filtrelenmeli."""
        cand_nokta = {'content': {'parts': [{'text': 'NO_TEXT.'}]}}
        self.assertIsNone(gemini_metin_ayristir(cand_nokta))

        cand_unlem = {'content': {'parts': [{'text': 'NO_TEXT!'}]}}
        self.assertIsNone(gemini_metin_ayristir(cand_unlem))

    def test_config_manager_notes_dir_gecersizse_app_dire_doner(self):
        """notes_dir geçersiz veya yazılamayan bir dizinse güvenle app_dir'e dönmeli (tüm işletim sistemlerinde)."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            dosya = os.path.join(tmp_dir, "dosya.txt")
            with open(dosya, "w", encoding="utf-8") as f:
                f.write("dosya")
            cfg = ConfigManager(app_dir=tmp_dir)
            cfg.notes_dir = os.path.join(dosya, "alt_klasor")  # Dosyanın altına dizin açılamaz
            self.assertEqual(cfg.notes_dir, tmp_dir)
            self.assertTrue(cfg.notes_dir_fallback_olustu)

    def test_ai_onay_verilmedikce_gemini_cagrilmaz(self):
        """ai_onay_verildi False iken API anahtarı ve ai_modu_aktif olsa bile Gemini'ye istek atılmamalı."""
        from src.engine import RecognitionEngine
        engine = RecognitionEngine()
        engine.gemini_vision = MagicMock()
        engine.windows_ink = MagicMock()
        engine.windows_ink.recognize.return_value = "Çevrimdışı Tanıma"

        config_mgr = MagicMock()
        config_mgr.gemini_api_key = "AIzaSyTest"
        config_mgr.ai_modu_aktif = True
        config_mgr.ai_onay_verildi = False

        resim = Image.new("RGB", (100, 100), "white")
        sonuc = engine.recognize(None, resim, config_mgr)

        engine.gemini_vision.tani.assert_not_called()
        self.assertEqual(sonuc, "Çevrimdışı Tanıma")

        # Onay verildiğinde Gemini çağrılmalı
        config_mgr.ai_onay_verildi = True
        engine.gemini_vision.tani.return_value = "Online Tanıma"
        sonuc_onayli = engine.recognize(None, resim, config_mgr)
        engine.gemini_vision.tani.assert_called_once_with(resim, config_mgr)
        self.assertEqual(sonuc_onayli, "Online Tanıma")


class TestInkSessionJestAkisi(unittest.TestCase):
    """
    Gerçek ArkaPlanNotDonusturucu üretim kodunu GUI ve donanım bağımsız test eder.
    Tkinter penceresi açmadan object.__new__ ile gerçek sınıfı kurup
    gerçek metotları (jestleri_kontrol_et, fare_birakildi, _debounce_kur vb.) doğrudan sınar.
    """

    def _olustur_gercek_app(self):
        app = object.__new__(ArkaPlanNotDonusturucu)
        app.window = MagicMock()
        app.root = app.window
        app.canvas = MagicMock()
        app.storage = MagicMock()
        app.config = MagicMock()
        app.config.basinc_duyarliligi_aktif = True
        app.engine = MagicMock()
        app.tray = MagicMock()
        app._debounce_timer = MagicMock()
        app._toast_timer = MagicMock()

        app.tam_ekran_mi = False
        app.pad_genislik = 880
        app.pad_yukseklik = 420
        app.pad_x = 20
        app.pad_y = 20
        app.cizim_yapildi = False
        app.isleniyor = False
        app.yazma_modu_aktif = True
        app.bekleyen_yeni_satir = 0
        app.bekleyen_tab = 0
        app.bekleme_suresi = 0.65
        app.otomatik_enter = False
        app.otomatik_yapistir = True
        app.cikis_hedefi = "cift"
        app.son_yazma_zamani = time.monotonic()
        app.stroke_baslangic_zamani = time.monotonic()

        app.titreme_filtresi = TitremeFiltresi()
        app.aktif_noktalar = []
        app.tum_stroke_noktalari = []
        app.undo_yigin = []
        app._son_gonderilen_resim = None
        app._son_gonderilen_vuruslar = []

        app.butonlari_ciz = MagicMock()
        app.tamponu_temizle = MagicMock()
        app.alt_cubuk_gecici_mesaj = MagicMock()
        return app

    def test_bos_tuvalde_dikey_cizgi_yeni_satir_ekler_donusturme_cagirmaz(self):
        """Gerçek ArkaPlanNotDonusturucu: Boş tuvalde dikey çizgi API çağırmaz, doğrudan yeni satır ekler."""
        app = self._olustur_gercek_app()
        app.tetikle_donusturme = MagicMock()

        app.aktif_noktalar = [Point(100, 50), Point(102, 80), Point(103, 110), Point(105, 160), Point(107, 220)]
        app.stroke_baslangic_zamani = time.monotonic() - 0.15

        jest_oldu = app.jestleri_kontrol_et()

        self.assertTrue(jest_oldu)
        app.tetikle_donusturme.assert_not_called()
        app.storage.yeni_satir_ekle.assert_called_once()

    def test_dolu_tuvalde_dikey_cizgi_donusturme_tetikler_ve_jest_cizgisi_resme_girmez(self):
        """Gerçek ArkaPlanNotDonusturucu: Dolu tuvalde dikey çizgi jesti görselden ayıklanıp dönüşüm tetiklenmeli."""
        app = self._olustur_gercek_app()
        app.tetikle_donusturme = MagicMock()

        # Tuvalde önceki gerçek el yazısı vuruşu var
        app.tum_stroke_noktalari = [[Point(10, 10), Point(20, 20)]]
        app.cizim_yapildi = True

        # Jest hareketi aktif noktalara geldi
        app.aktif_noktalar = [Point(100, 50), Point(102, 80), Point(103, 110), Point(105, 160), Point(107, 220)]
        app.stroke_baslangic_zamani = time.monotonic() - 0.15

        jest_oldu = app.jestleri_kontrol_et()

        self.assertTrue(jest_oldu)
        app.tetikle_donusturme.assert_called_once()
        self.assertEqual(app.bekleyen_yeni_satir, 1)

        # Üretilen görüntüde dikey çizgi (100, 50 -> 107, 220) OLMAMALI, yalnız tum_stroke_noktalari bulunmalı
        resim = app.stroke_noktalarindan_resim_uret(app.tum_stroke_noktalari)
        self.assertEqual(resim.getpixel((105, 160)), (255, 255, 255))

    def test_donusum_surerken_yazilan_kelime_donusum_bitince_debounce_kurar(self):
        """Gerçek ArkaPlanNotDonusturucu: Dönüşüm sırasında yeni kelime yazılırsa, dönüşüm tamamlanınca debounce zamanlayıcısı kurulmalı."""
        app = self._olustur_gercek_app()
        app.isleniyor = True

        # Kullanıcı vuruşu tamamladı
        app._vurus_bitti([Point(50, 50), Point(60, 60), Point(70, 70)], 0.25)

        self.assertTrue(app.cizim_yapildi)
        # Dönüşüm sürdüğü için zamanlayıcı başlamamalı
        app._debounce_timer.start.assert_not_called()

        # Arka plan dönüşümü tamamlandı ve UI thread'e bilgi geldi:
        app._donusturme_tamamlandi_bos()

        # Artık isleniyor False ve _debounce_kur çalışarak QTimer.start'ı tetikledi!
        self.assertFalse(app.isleniyor)
        self.assertTrue(app._debounce_timer.start.called)
        cagri_ms = app._debounce_timer.start.call_args[0][0]
        self.assertGreaterEqual(cagri_ms, 60)
        self.assertLessEqual(cagri_ms, int(app.bekleme_suresi * 1000))

    def test_debounce_gecen_sureye_gore_kalan_sureyi_hesaplar(self):
        """Kullanıcı çizimi bitireli 500ms olmuşsa debounce kalan ~150ms kurmalı; süre dolmuşsa en az 60ms kurmalı."""
        app = self._olustur_gercek_app()
        app.cizim_yapildi = True
        app.isleniyor = False
        app.bekleme_suresi = 0.65

        # 1. 0.50 saniye önce yazılmış
        app.son_yazma_zamani = time.monotonic() - 0.50
        app._debounce_kur()
        cagri_ms = app._debounce_timer.start.call_args[0][0]
        self.assertAlmostEqual(cagri_ms, 150, delta=40)

        # 2. 1.0 saniye önce yazılmış (süre çoktan dolmuş)
        app.son_yazma_zamani = time.monotonic() - 1.0
        app._debounce_kur()
        cagri_ms_gecikmeli = app._debounce_timer.start.call_args[0][0]
        self.assertIn(cagri_ms_gecikmeli, (60, 100))

    def test_donusum_surerken_dikey_cizgi_cizgiyi_tuvalden_ve_resimden_temizler(self):
        """Gerçek ArkaPlanNotDonusturucu: Dönüşüm sürerken gelen fiskede jest çizgisi tuval vuruşlarına karışmamalı."""
        app = self._olustur_gercek_app()
        app.isleniyor = True

        app.aktif_noktalar = [Point(100, 50), Point(102, 80), Point(103, 110), Point(105, 160), Point(107, 220)]
        app.stroke_baslangic_zamani = time.monotonic() - 0.15

        jest_oldu = app.jestleri_kontrol_et()

        self.assertTrue(jest_oldu)
        self.assertEqual(app.bekleyen_yeni_satir, 1)
        self.assertEqual(app.aktif_noktalar, [])
        resim = app.stroke_noktalarindan_resim_uret(app.tum_stroke_noktalari)
        self.assertEqual(resim.getpixel((105, 160)), (255, 255, 255))

    def test_titreme_filtresi_mikro_paraziti_yutar(self):
        """Sensörün 1.2 pikselden az mikro titreşimlerinde None dönerek gürültüyü yok etmeli."""
        filtre = TitremeFiltresi(aktif=True, min_mesafe=1.5)
        p1 = filtre.baslat(100.0, 100.0, t=1.0)
        self.assertEqual(p1.x, 100.0)
        self.assertEqual(p1.y, 100.0)

        # 0.5 piksellik mikro titreşim
        p_gurultu = filtre.filtrele(100.3, 100.4, t=1.05)
        self.assertIsNone(p_gurultu)

    def test_titreme_filtresi_yavas_yazarken_yumusatir(self):
        """Yavaş çizimde dinamik alfa düşerek ani sıçramayı yumuşatmalı."""
        filtre = TitremeFiltresi(aktif=True, min_mesafe=1.0, min_alfa=0.25, maks_alfa=0.90, hiz_esigi=200.0)
        filtre.baslat(100.0, 100.0, t=1.0)

        # Yavaşça sağa 10 piksel hareket (hız = 10 px / 1.0 saniye = 10 px/s, çok yavaş)
        p = filtre.filtrele(110.0, 100.0, t=2.0)
        self.assertIsNotNone(p)
        # Filtrelenmiş X değeri ham 110 yerine yumuşatılarak ~102.5 civarında olmalı
        self.assertLess(p.x, 105.0)
        self.assertGreater(p.x, 100.5)

    def test_titreme_filtresi_hizli_cizgide_gecikmesiz_takip_eder(self):
        """Hızlı fiske veya çizgide alfa maksimuma çıkarak kalemi anında takip etmeli."""
        filtre = TitremeFiltresi(aktif=True, min_mesafe=1.0, min_alfa=0.25, maks_alfa=0.95, hiz_esigi=100.0)
        filtre.baslat(100.0, 100.0, t=1.0)

        # 0.05 saniyede 100 piksel hareket (hız = 2000 px/s, çok hızlı)
        p = filtre.filtrele(200.0, 100.0, t=1.05)
        self.assertIsNotNone(p)
        # Hızlı vuruşta nokta neredeyse doğrudan kalemin ucuna ulaşmalı
        self.assertGreater(p.x, 190.0)

    def test_titreme_filtresi_devre_disiyken_ham_koordinat_doner(self):
        """Filtre kapalıysa mikro titreşimler de dahil her nokta olduğu gibi iletilmeli."""
        filtre = TitremeFiltresi(aktif=False, min_mesafe=2.0)
        filtre.baslat(100.0, 100.0)
        p = filtre.filtrele(100.2, 100.1)
        self.assertIsNotNone(p)
        self.assertEqual(p.x, 100.2)
        self.assertEqual(p.y, 100.1)

    def test_titreme_filtresi_sifirla_hafizayi_temizler(self):
        """Vuruş bırakıldığında sifirla() hafızayı temizlemeli, yeni vuruş bağımsız başlamalı."""
        filtre = TitremeFiltresi(aktif=True)
        filtre.baslat(50.0, 50.0)
        filtre.filtrele(60.0, 60.0)
        filtre.sifirla()

        self.assertIsNone(filtre.son_filtrelenmis_x)
        self.assertIsNone(filtre.son_filtrelenmis_y)
        p_yeni = filtre.filtrele(200.0, 200.0)
        self.assertEqual(p_yeni.x, 200.0)
        self.assertEqual(p_yeni.y, 200.0)

    def test_cikis_hedefi_config_varsayilan_ve_gecerlilik(self):
        """ConfigManager cikis_hedefi ayarını varsayılan 'cift' olarak yüklemeli, geçersiz değerleri 'cift' yapmalı."""
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg = ConfigManager(tmpdir)
            self.assertEqual(cfg.cikis_hedefi, "cift")

            # Geçersiz değer ile kaydetme simülasyonu
            cfg_path = os.path.join(tmpdir, "config.json")
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump({"cikis_hedefi": "gecersiz_mod"}, f)

            cfg2 = ConfigManager(tmpdir)
            self.assertEqual(cfg2.cikis_hedefi, "cift")

            # Geçerli modlar (ekran, txt)
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump({"cikis_hedefi": "ekran"}, f)
            cfg3 = ConfigManager(tmpdir)
            self.assertEqual(cfg3.cikis_hedefi, "ekran")

    def test_cikis_hedefi_dongusu(self):
        """cikis_hedefi_degistir() sırasıyla cift -> ekran -> txt -> cift döngüsünü işletmeli."""
        app = self._olustur_gercek_app()
        app.alt_cubuk_gecici_mesaj = MagicMock()
        app.cikis_hedefi = "cift"

        app.cikis_hedefi_degistir()
        self.assertEqual(app.cikis_hedefi, "ekran")
        self.assertEqual(app.config.cikis_hedefi, "ekran")
        app.config.kaydet.assert_called()

        app.cikis_hedefi_degistir()
        self.assertEqual(app.cikis_hedefi, "txt")

        app.cikis_hedefi_degistir()
        self.assertEqual(app.cikis_hedefi, "cift")

        # Doğrudan atama
        app.cikis_hedefi_degistir("ekran")
        self.assertEqual(app.cikis_hedefi, "ekran")

    def test_cikis_hedefi_sadece_ekran_modunda_deftere_yazmaz(self):
        """'ekran' modunda panoya_ve_dosyaya_aktar deftere (storage) yazmamalı, panoyu ezmeden ekrana yazmalı."""
        app = self._olustur_gercek_app()
        app.cikis_hedefi = "ekran"
        app._debounce_kur = MagicMock()

        with patch("threading.Thread") as mock_thread:
            app.panoya_ve_dosyaya_aktar("Merhaba Dunya")
            app.storage.metin_kaydet.assert_not_called()
            app.root.clipboard_append.assert_not_called()
            self.assertTrue(mock_thread.called)

    def test_cikis_hedefi_sadece_txt_modunda_ekrana_yapistirmaz(self):
        """'txt' modunda panoya_ve_dosyaya_aktar deftere (storage) yazmalı, panoya veya ekrana dokunmamalı."""
        app = self._olustur_gercek_app()
        app.cikis_hedefi = "txt"
        app._debounce_kur = MagicMock()

        with patch("threading.Thread") as mock_thread:
            app.panoya_ve_dosyaya_aktar("Gizli Not")
            app.storage.metin_kaydet.assert_called_once_with("Gizli Not")
            # Pano veya ekrana yapıştırma thread'i başlatılmamalı
            app.root.clipboard_append.assert_not_called()
            mock_thread.assert_not_called()

    def test_cikis_hedefi_cift_modunda_her_ikisine_de_yazar(self):
        """'cift' modunda hem storage.metin_kaydet hem de panoyu ezmeden ekrana doğrudan yazma çalışmalı."""
        app = self._olustur_gercek_app()
        app.cikis_hedefi = "cift"
        app._debounce_kur = MagicMock()

        with patch("threading.Thread") as mock_thread:
            app.panoya_ve_dosyaya_aktar("Cift Mod Metni")
            app.storage.metin_kaydet.assert_called_once_with("Cift Mod Metni")
            app.root.clipboard_append.assert_not_called()
            self.assertTrue(mock_thread.called)

    def test_bekleme_suresi_ayarlari(self):
        """bekleme_suresi config'den yüklenmeli ve bekleme_suresi_ayarla ile sınırlandırılarak güncellenmeli."""
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg = ConfigManager(tmpdir)
            self.assertAlmostEqual(cfg.bekleme_suresi, 2.5)

            cfg_path = os.path.join(tmpdir, "config.json")
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump({"bekleme_suresi": 3.5}, f)
            cfg2 = ConfigManager(tmpdir)
            self.assertAlmostEqual(cfg2.bekleme_suresi, 3.5)

        app = self._olustur_gercek_app()
        app.alt_cubuk_gecici_mesaj = MagicMock()
        app.bekleme_suresi_ayarla(2.0)
        self.assertAlmostEqual(app.bekleme_suresi, 2.0)
        self.assertAlmostEqual(app.config.bekleme_suresi, 2.0)
        app.config.kaydet.assert_called()

        # Alt ve üst sınır kontrolü (min 0.4, max 5.0)
        app.bekleme_suresi_ayarla(0.1)
        self.assertAlmostEqual(app.bekleme_suresi, 0.4)
        app.bekleme_suresi_ayarla(10.0)
        self.assertAlmostEqual(app.bekleme_suresi, 5.0)
        # Manuel mod kontrolü (0.0)
        app.bekleme_suresi_ayarla(0.0)
        self.assertAlmostEqual(app.bekleme_suresi, 0.0)

    def test_karalama_jesti_yalnizca_kesisen_vurusu_siler(self):
        """Karalama kutusuyla kesişen vuruş silinmeli, uzaktaki diğer vuruşlar korunmalı."""
        app = self._olustur_gercek_app()
        app.config.karalama_silme_aktif = True
        app.undo_yigin = []
        sol_kelime = [Point(20, 50), Point(40, 55), Point(60, 50)]
        sag_kelime = [Point(300, 100), Point(330, 105), Point(360, 100)]
        app.tum_stroke_noktalari = [sol_kelime, sag_kelime]
        app.cizim_yapildi = True

        # Yalnızca sağdaki kelimenin (x=290..386) üzerinde ileri-geri karalama
        karalama = []
        x = 300
        yon = 1
        for _ in range(8):
            for _ in range(3):
                x += yon * 12
                karalama.append(Point(x, 102))
            yon *= -1
        app.aktif_noktalar = karalama

        self.assertTrue(app.jestleri_kontrol_et())
        self.assertEqual(len(app.tum_stroke_noktalari), 1)
        self.assertEqual(app.tum_stroke_noktalari[0][0].x, 20)
        self.assertTrue(app.cizim_yapildi)
        self.assertEqual(len(app.undo_yigin), 1)

    def test_windows_ink_turkce_sezgisi_varsayilan_kapali(self):
        """WindowsInkRecognizer._aday_sec varsayılan olarak 1. adayı ('sis') korumalı; sezgi açıkken eşit uzunluklu 2. adayı seçebilmeli."""
        from src.engine import WindowsInkRecognizer
        adaylar = ["sis", "şiş", "süs"]
        self.assertEqual(WindowsInkRecognizer._aday_sec(adaylar, turkce_sezgi=False), "sis")
        self.assertEqual(WindowsInkRecognizer._aday_sec(adaylar, turkce_sezgi=True), "şiş")
        # Farklı uzunluktaki alakasız 2. aday seçilmemeli
        self.assertEqual(WindowsInkRecognizer._aday_sec(["on", "öğrenci"], turkce_sezgi=True), "on")

    def test_opaklik_config_kalicilik_ve_sinirlama(self):
        """Mini Pad ve Tam Ekran opaklık değerleri config.json'a kaydedilmeli ve geçersiz aralıklar sınırlandırılmalı."""
        with tempfile.TemporaryDirectory() as tmp:
            cfg = ConfigManager(app_dir=tmp)
            self.assertAlmostEqual(cfg.pad_opaklik, 0.85)
            self.assertAlmostEqual(cfg.tam_ekran_opaklik, 0.36)

            cfg.pad_opaklik = 0.55
            cfg.tam_ekran_opaklik = 0.25
            cfg.kaydet()

            cfg2 = ConfigManager(app_dir=tmp)
            self.assertAlmostEqual(cfg2.pad_opaklik, 0.55)
            self.assertAlmostEqual(cfg2.tam_ekran_opaklik, 0.25)

            # Sınır dışı değerler güvenli aralığa çekilmeli
            with open(cfg.config_dosyasi, "r", encoding="utf-8") as f:
                data = json.load(f)
            data["pad_opaklik"] = 0.0
            data["tam_ekran_opaklik"] = 2.5
            with open(cfg.config_dosyasi, "w", encoding="utf-8") as f:
                json.dump(data, f)

            cfg3 = ConfigManager(app_dir=tmp)
            self.assertAlmostEqual(cfg3.pad_opaklik, 0.15)
            self.assertAlmostEqual(cfg3.tam_ekran_opaklik, 1.0)

    def test_opaklik_degisti_mod_bazli_guncelleme(self):
        """_opaklik_degisti aktif moda (Mini Pad / Tam Ekran) göre doğru opaklık alanını güncellemeli."""
        app = self._olustur_gercek_app()
        app.tam_ekran_mi = False
        app.config.pad_opaklik = 0.85
        app.config.tam_ekran_opaklik = 0.36
        app.config.kaydet = MagicMock()

        app._opaklik_degisti(60)
        self.assertAlmostEqual(app.config.pad_opaklik, 0.60)
        self.assertAlmostEqual(app.config.tam_ekran_opaklik, 0.36)

        app.tam_ekran_mi = True
        app._opaklik_degisti(20)
        self.assertAlmostEqual(app.config.tam_ekran_opaklik, 0.20)
        self.assertAlmostEqual(app.config.pad_opaklik, 0.60)

    def test_raw_input_siniflandirma_kalem_ve_mouse_ayrimi(self):
        """HID Pen ve mutlak konumlu tablet paketleri 'pen', fiziksel mouse 'mouse', sentetik paket None dönmeli."""
        from src.window import (
            MOUSE_MOVE_ABSOLUTE,
            RIM_TYPEHID,
            RIM_TYPEMOUSE,
            classify_raw_input,
        )

        self.assertEqual(classify_raw_input(RIM_TYPEHID, 1234, 0), "pen")
        self.assertEqual(classify_raw_input(RIM_TYPEMOUSE, 1234, MOUSE_MOVE_ABSOLUTE), "pen")
        self.assertIsNone(classify_raw_input(RIM_TYPEMOUSE, 0, 0))
        self.assertEqual(classify_raw_input(RIM_TYPEMOUSE, 5678, 0), "mouse")

    def test_hayalet_tuval_tiklama_gecirgenlik_akisi(self):
        """Mouse tuvaldeyken geçirgen, başlık/alt çubuktayken tıklanabilir, kalem gelince anında yakalayıcı olmalı."""
        from src.window import WS_EX_LAYERED, WS_EX_TRANSPARENT, WindowStyleController

        fake_user32 = MagicMock()
        style_state = {"val": WS_EX_LAYERED}
        fake_user32.GetParent.return_value = 0
        fake_user32.GetWindowLongW.side_effect = lambda hwnd, idx: style_state["val"]

        def _set_long(hwnd, idx, val):
            style_state["val"] = val
            return val

        fake_user32.SetWindowLongW.side_effect = _set_long
        fake_win = MagicMock()
        fake_win.winId.return_value = 4242

        app = self._olustur_gercek_app()
        app.yazma_modu_aktif = True
        app.config.hayalet_tuval_aktif = True
        app.window_styles = WindowStyleController(fake_win, fake_user32)
        app._son_kalem_raw_zamani = 0.0

        # Mouse tuvalin üzerindeyken WS_EX_TRANSPARENT açılmalı
        app._imlec_arayuz_cubugunda_mi = MagicMock(return_value=False)
        app._son_mouse_raw_zamani = 0.0
        app._raw_input_olayi("mouse")
        self.assertTrue(bool(style_state["val"] & WS_EX_TRANSPARENT))

        # Mouse başlık/alt çubuğa gelince (throttle penceresi sonrası) WS_EX_TRANSPARENT kapanmalı
        app._imlec_arayuz_cubugunda_mi = MagicMock(return_value=True)
        app._son_mouse_raw_zamani = 0.0
        app._raw_input_olayi("mouse")
        self.assertFalse(bool(style_state["val"] & WS_EX_TRANSPARENT))

        # Mouse tekrar tuvale geçince geçirgen olmalı, kalem gelince anında kapanmalı
        app._imlec_arayuz_cubugunda_mi = MagicMock(return_value=False)
        app._son_mouse_raw_zamani = 0.0
        app._raw_input_olayi("mouse")
        self.assertTrue(bool(style_state["val"] & WS_EX_TRANSPARENT))
        app._raw_input_olayi("pen")
        self.assertFalse(bool(style_state["val"] & WS_EX_TRANSPARENT))

        # Kalem sonrası 250ms koruma penceresinde gelen mouse paketi geçirgenliği açmamalı
        app._son_mouse_raw_zamani = 0.0
        app._raw_input_olayi("mouse")
        self.assertFalse(bool(style_state["val"] & WS_EX_TRANSPARENT))

    def test_hayalet_tuval_ve_kilit_config_kaliciligi(self):
        """hayalet_tuval_aktif ve pad_kilitli ayarları config.json üzerinden kalıcı olmalı."""
        with tempfile.TemporaryDirectory() as tmp:
            cfg = ConfigManager(app_dir=tmp)
            self.assertTrue(cfg.hayalet_tuval_aktif)
            self.assertFalse(cfg.pad_kilitli)

            cfg.hayalet_tuval_aktif = False
            cfg.pad_kilitli = True
            cfg.kaydet()

            cfg2 = ConfigManager(app_dir=tmp)
            self.assertFalse(cfg2.hayalet_tuval_aktif)
            self.assertTrue(cfg2.pad_kilitli)

    def test_bubble_konum_kaliciligi(self):
        """Yüzer simge konumu config.json üzerinden kalıcı olmalı."""
        with tempfile.TemporaryDirectory() as tmp:
            cfg = ConfigManager(app_dir=tmp)
            cfg.bubble_x = 1820
            cfg.bubble_y = 950
            cfg.kaydet()

            cfg2 = ConfigManager(app_dir=tmp)
            self.assertEqual(cfg2.bubble_x, 1820)
            self.assertEqual(cfg2.bubble_y, 950)

    def test_i18n_tr_en_ve_kullanici_dil_dosyasi_yukleme(self):
        """Yerleşik TR/EN çevirileri, eksik anahtar fallback'i ve kullanıcı .json dil yükleme çalışmalı."""
        from src.i18n import LocalizationManager

        with tempfile.TemporaryDirectory() as tmp:
            mgr = LocalizationManager(app_dir=tmp, lang="tr")
            self.assertEqual(mgr.active_language, "tr")
            self.assertEqual(mgr.t("btn.send"), "Gönder")

            mgr.set_language("en")
            self.assertEqual(mgr.active_language, "en")
            self.assertEqual(mgr.t("btn.send"), "Send")

            # Kullanıcı özel Almanca dil dosyası yüklesin (kısmi çeviri)
            de_src = os.path.join(tmp, "custom_de.json")
            with open(de_src, "w", encoding="utf-8") as f:
                json.dump({"_meta": {"code": "de", "name": "Deutsch"}, "btn.send": "Senden"}, f)

            code, name = mgr.import_language_file(de_src)
            self.assertEqual((code, name), ("de", "Deutsch"))
            mgr.set_language("de")
            self.assertEqual(mgr.t("btn.send"), "Senden")
            # Çevrilmemiş anahtar İngilizce'ye düşmeli (çökmemeli)
            self.assertEqual(mgr.t("btn.clear"), "Clear")

    def test_tanima_dili_prompt_ve_config_kaliciligi(self):
        """Gemini prompt'u tanıma diline göre dinamik üretilmeli ve dil ayarları config.json'da saklanmalı."""
        p_tr = GeminiVisionRecognizer.istek_metni_olustur("tr")
        p_en = GeminiVisionRecognizer.istek_metni_olustur("en")
        p_auto = GeminiVisionRecognizer.istek_metni_olustur("auto")
        self.assertIn("Türkçe", p_tr)
        self.assertIn("English", p_en)
        self.assertIn("original language", p_auto)

        with tempfile.TemporaryDirectory() as tmp:
            cfg = ConfigManager(app_dir=tmp)
            cfg.ui_dili = "en"
            cfg.tanima_dili = "de"
            cfg.kaydet()

            cfg2 = ConfigManager(app_dir=tmp)
            self.assertEqual(cfg2.ui_dili, "en")
            self.assertEqual(cfg2.tanima_dili, "de")

    def test_denetim_bulgulari_regresyonlari(self):
        """get_i18n app_dir yenileme, tiklama_gecirgen hedef yoksa önbellek koruması ve katlamada debounce iptali."""
        from src.i18n import get_i18n
        from src.window import WindowStyleController

        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            m1 = get_i18n(app_dir=d1, lang="tr")
            self.assertEqual(os.path.abspath(m1.app_dir), os.path.abspath(d1))
            m2 = get_i18n(app_dir=d2, lang="en")
            self.assertEqual(os.path.abspath(m2.app_dir), os.path.abspath(d2))
            self.assertEqual(m2.active_language, "en")

        # target=None iken _click_through_aktif yanlışlıkla True'ya kilitlenmemeli
        fake_user32 = MagicMock()
        fake_win = MagicMock()
        fake_win.winId.return_value = 0
        wsc = WindowStyleController(fake_win, fake_user32)
        wsc.tiklama_gecirgen_ayarla(True)
        self.assertFalse(wsc._click_through_aktif)

        # yuzer_simgeye_katla aktif debounce zamanlayıcısını iptal etmeli
        app = self._olustur_gercek_app()
        app._debounce_iptal = MagicMock()
        app.floating_bubble = None
        app.window = None
        app.yuzer_simgeye_katla()
        app._debounce_iptal.assert_called_once()


if __name__ == "__main__":
    unittest.main()
