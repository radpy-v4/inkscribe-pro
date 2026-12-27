import io
import time
import json
import base64
import asyncio
import urllib.request
import urllib.error
from PIL import Image
from .config import logger
try:
    import winrt.windows.ui.input.inking as inking
except Exception as _e:
    inking = None
    logger.warning(f"[Windows Ink] winrt import edilemedi: {_e}")


SUPPORTED_RECOGNITION_LANGUAGES = [
    ("auto", "Auto (Multi-Language)", ()),
    ("tr", "Türkçe (Turkish)", ("turkish", "türk", "tr-", "tr")),
    ("en", "English", ("english", "en-us", "en-gb", "en-")),
    ("de", "Deutsch (German)", ("german", "deutsch", "de-")),
    ("fr", "Français (French)", ("french", "français", "francais", "fr-")),
    ("es", "Español (Spanish)", ("spanish", "español", "espanol", "es-")),
    ("it", "Italiano (Italian)", ("italian", "italiano", "it-")),
    ("pt", "Português (Portuguese)", ("portuguese", "português", "pt-")),
    ("ru", "Русский (Russian)", ("russian", "русский", "ru-")),
    ("ar", "العربية (Arabic)", ("arabic", "ar-")),
    ("ja", "日本語 (Japanese)", ("japanese", "ja-")),
    ("ko", "한국어 (Korean)", ("korean", "ko-")),
    ("zh", "中文 (Chinese)", ("chinese", "zh-")),
]

_LANG_LABELS = {code: label for code, label, _ in SUPPORTED_RECOGNITION_LANGUAGES}
_LANG_MATCH_TOKENS = {code: tokens for code, _, tokens in SUPPORTED_RECOGNITION_LANGUAGES}


def tanima_dili_seceneklerini_olustur(installed_recognizers=None):
    """
    Build recognition language dropdown entries from installed Windows Ink recognizers
    (InkRecognizerContainer.GetRecognizers()). Falls back to static list only if none found.
    Returns ([(label, data_value), ...], is_dynamic: bool).
    """
    recognizers = [str(r).strip() for r in (installed_recognizers or []) if str(r).strip()]
    seen = set()
    unique_recs = []
    for r in recognizers:
        key = r.lower()
        if key not in seen:
            seen.add(key)
            unique_recs.append(r)

    if unique_recs:
        options = [(None, "auto")]
        for r in unique_recs:
            options.append((r, r))
        return options, True

    options = [(None, "auto")]
    for code, label, _ in SUPPORTED_RECOGNITION_LANGUAGES:
        if code != "auto":
            options.append((f"{label} ({code})", code))
    return options, False


def gemini_metin_ayristir(candidate):
    """Gemini API aday yanıtından temiz el yazısı metnini ayıklar."""
    finish_reason = candidate.get('finishReason', '')
    if finish_reason and finish_reason != 'STOP':
        logger.warning(f"[AI Vision] Sıradışı finishReason: {finish_reason}")

    content_obj = candidate.get('content', {})
    parts_list = content_obj.get('parts', [])
    txt = ''.join(p.get('text', '') for p in parts_list if isinstance(p, dict)).strip()

    if txt.startswith("```") and txt.endswith("```"):
        lines = txt.split("\n")
        txt = "\n".join(lines[1:-1]).strip() if len(lines) >= 3 else txt.replace("```", "").strip()

    temiz_kod = txt.strip().strip("`'\".,!?:; \n\r\t").upper()
    if temiz_kod == "NO_TEXT":
        return None

    txt_lower = txt.strip().lower()
    temiz_cumle = txt_lower.strip("`'\".,!?:; \n\r\t")
    geveze_kaliplar = (
        "herhangi bir el yazısı", "el yazısı bulunamadı", "el yazısı göremiyorum",
        "metin bulunamadı", "metin göremiyorum", "okunabilir bir metin yok",
        "görselde el yazısı yok", "yazı bulunamadı", "görselde yazı yok",
        "no handwritten text", "no text found", "no readable text",
        "cannot see any text", "there is no text", "no text in the image",
    )
    red_baslangiclari = (
        "görüntüde ", "görselde ", "resimde ", "bu görselde ", "bu görüntüde ",
        "üzgünüm", "maalesef", "herhangi bir ", "el yazısı ", "metin ", "okunabilir ", "yazı bulunamadı",
        "sorry", "i cannot ", "i can't ", "there is no ", "no text", "the image ",
    )
    if temiz_cumle in geveze_kaliplar or (
        temiz_cumle.startswith(red_baslangiclari) and any(k in temiz_cumle for k in geveze_kaliplar)
    ):
        return None

    return txt if txt else None


class WindowsInkRecognizer:
    """100% Çevrimdışı, Donanım Hızlandırmalı Yerel Windows Ink El Yazısı Motoru."""

    def __init__(self, lang="auto"):
        if not inking:
            logger.warning("[Windows Ink] winrt modülü bulunamadı. Offline motor devre dışı.")
            self.ink_container = None
            self.secilen_motor_adi = "Mevcut Değil"
            return

        logger.info("[1/3] Windows Yerel El Yazısı Tanıma Motoru (Windows Ink) başlatılıyor...")
        self.ink_container = inking.InkRecognizerContainer()
        self.secilen_motor_adi = "Varsayılan"
        self._varsayilan_tanici = None
        try:
            recs = list(self.ink_container.get_recognizers())
            if recs:
                self._varsayilan_tanici = recs[0]
                self.secilen_motor_adi = recs[0].name
        except Exception:
            pass
        self.set_language(lang)
        logger.info(f"[2/3] El yazısı motoru hazır: {self.secilen_motor_adi} (100% Çevrimdışı & Donanım Hızlandırmalı)")

    def available_recognizers(self):
        if not self.ink_container:
            return []
        try:
            return [r.name for r in self.ink_container.get_recognizers()]
        except Exception:
            return []

    def set_language(self, lang="auto"):
        if not self.ink_container:
            return self.secilen_motor_adi
        req = str(lang or "auto").strip()
        req_lower = req.lower()
        try:
            recognizers = list(self.ink_container.get_recognizers())
            if not recognizers:
                return self.secilen_motor_adi
            if req_lower == "auto":
                if getattr(self, "_varsayilan_tanici", None) is not None:
                    self.ink_container.set_default_recognizer(self._varsayilan_tanici)
                    self.secilen_motor_adi = self._varsayilan_tanici.name
                return self.secilen_motor_adi
            tokens = _LANG_MATCH_TOKENS.get(req_lower, (req_lower,))

            chosen = None
            for r in recognizers:
                name = r.name.lower()
                if name == req_lower:
                    chosen = r
                    break
            if chosen is None:
                for r in recognizers:
                    name = r.name.lower()
                    if any(tok in name for tok in tokens):
                        chosen = r
                        break
            if chosen is not None:
                self.ink_container.set_default_recognizer(chosen)
                self.secilen_motor_adi = chosen.name
        except Exception as e:
            logger.warning(f"[Windows Ink] Dil tanıyıcı seçilirken istisna ({e}). Varsayılan motor devrede.")
        return self.secilen_motor_adi

    @staticmethod
    def _aday_sec(candidates, turkce_sezgi=False):
        if not candidates:
            return ""
        secilen = candidates[0].strip()
        if not turkce_sezgi:
            return secilen
        turkce_harfler = set("çğıöşüÇĞİÖŞÜ")
        if any(ch in turkce_harfler for ch in secilen):
            return secilen
        for cand in candidates[1:2]:
            c_strip = cand.strip()
            if len(c_strip) == len(secilen) and any(ch in turkce_harfler for ch in c_strip):
                return c_strip
        return secilen

    def recognize(self, stroke_container, turkce_sezgi=False):
        if not inking or not self.ink_container or not stroke_container:
            return None

        async def run_recognition():
            return await self.ink_container.recognize_async(stroke_container, inking.InkRecognitionTarget.ALL)

        results = asyncio.run(run_recognition())
        if not results:
            return None
        kelimeler = []
        for res in results:
            secilen = self._aday_sec(list(res.get_text_candidates()), turkce_sezgi=turkce_sezgi)
            if secilen:
                kelimeler.append(secilen)
        return " ".join(kelimeler).strip() if kelimeler else None


class GeminiVisionRecognizer:
    """Google Gemini Vision REST API İstemcisi - Model Yedekleme & Hata Korumalı."""

    _ISTEK_METNI = (
        'Sadece bu görseldeki Türkçe el yazısını oku. '
        'Görselde hiçbir el yazısı veya metin yoksa sadece "NO_TEXT" yaz. '
        'Başka hiçbir açıklama yapma:'
    )

    @classmethod
    def istek_metni_olustur(cls, tanima_dili="auto"):
        code = str(tanima_dili or "auto").strip()
        code_lower = code.lower()
        if code_lower == "tr":
            return cls._ISTEK_METNI
        if code_lower == "auto":
            return (
                'Transcribe only the handwritten text in this image in its original language, '
                'preserving exact spelling and diacritics without translating. '
                'If there is no handwritten text, reply only with "NO_TEXT". '
                'Do not add any explanation:'
            )
        lang_label = _LANG_LABELS.get(code_lower, code)
        return (
            f'Transcribe only the handwritten {lang_label} text in this image, '
            'preserving exact spelling and diacritics. '
            'If there is no handwritten text, reply only with "NO_TEXT". '
            'Do not add any explanation:'
        )

    @staticmethod
    def modelleri_listele(api_key, timeout=4.0):
        """
        Gemini REST API models.list uç noktasından generateContent destekleyen
        güncel görsel/metin modellerini çeker ve API anahtarını doğrular.
        Dönüş: (basarili: bool, modeller: list[str], hata_mesaji: str)
        """
        key = (api_key or "").strip()
        if not key:
            return False, [], "API anahtarı boş."
        url = "https://generativelanguage.googleapis.com/v1beta/models"
        req = urllib.request.Request(url, headers={"X-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=float(timeout)) as resp:
                veri = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            detay = err.read().decode("utf-8", errors="ignore")
            return False, [], f"HTTP {err.code}: {detay[:140]}"
        except Exception as exc:
            return False, [], str(exc)

        hariç_kelimeler = ("embedding", "imagen", "veo", "tts", "audio", "aqa", "bisheng")
        uygun = []
        for item in veri.get("models", []):
            if not isinstance(item, dict):
                continue
            methods = item.get("supportedGenerationMethods") or []
            if "generateContent" not in methods:
                continue
            ad = str(item.get("name", "")).replace("models/", "").strip()
            if not ad or any(k in ad.lower() for k in hariç_kelimeler):
                continue
            uygun.append(ad)

        # Hızlı 'flash' modellerini listenin başında sırala
        uygun.sort(key=lambda m: (0 if "flash-lite" in m else (1 if "flash" in m else 2), m))
        if not uygun:
            return False, [], "Uygun generateContent modeli bulunamadı."
        return True, uygun, ""

    @staticmethod
    def _gorsel_hazirla(kirpilmis_resim):
        w, h = kirpilmis_resim.size
        if w > 650:
            h = max(1, int(h * (650 / w)))
            kirpilmis_resim = kirpilmis_resim.resize((650, h), Image.Resampling.BILINEAR)
        buf = io.BytesIO()
        kirpilmis_resim.convert("RGB").save(buf, format="JPEG", quality=78)
        return base64.b64encode(buf.getvalue()).decode('utf-8')

    @classmethod
    def _payload_olustur(cls, b64_data, model_adi, config_mgr):
        istek = cls.istek_metni_olustur(getattr(config_mgr, "tanima_dili", "auto"))
        payload = {
            'contents': [{'parts': [
                {'text': istek},
                {'inline_data': {'mime_type': 'image/jpeg', 'data': b64_data}}
            ]}],
            'generationConfig': {'temperature': 0.0, 'maxOutputTokens': 500}
        }
        if model_adi not in config_mgr.thinking_desteklemeyenler:
            payload['generationConfig']['thinkingConfig'] = {'thinkingBudget': 0}
        return payload

    @staticmethod
    def _model_cagrisi(model_adi, gonderi_verisi, headers, call_timeout):
        url = f'https://generativelanguage.googleapis.com/v1beta/models/{model_adi}:generateContent'
        request = urllib.request.Request(url, data=json.dumps(gonderi_verisi).encode('utf-8'), headers=headers)
        with urllib.request.urlopen(request, timeout=call_timeout) as resp:
            return json.loads(resp.read().decode())

    def _thinking_hatasi_tekrar_dene(self, model_adi, payload, headers, config_mgr, baslangic_zamani, toplam_butce):
        logger.info(f"[AI Vision] '{model_adi}' thinkingConfig ayarını reddetti; parametresiz bir kez deneniyor.")
        config_mgr.thinking_desteklemeyenler.add(model_adi)
        config_mgr.kaydet()
        retry_payload = dict(payload)
        retry_payload['generationConfig'] = dict(payload['generationConfig'])
        retry_payload['generationConfig'].pop('thinkingConfig', None)
        kalan_butce = toplam_butce - (time.monotonic() - baslangic_zamani)
        if kalan_butce <= 0.2:
            logger.warning(f"[AI Vision] Toplam {toplam_butce}s süre bütçesi doldu. Yerel Windows Ink motoruna geçiliyor...")
            return None
        retry_timeout = min(float(config_mgr.gemini_timeout), max(0.1, kalan_butce))
        try:
            return self._model_cagrisi(model_adi, retry_payload, headers, retry_timeout)
        except urllib.error.HTTPError as retry_err:
            retry_hata = retry_err.read().decode('utf-8', errors='ignore')
            logger.error(f"[AI Vision API Hatası]: HTTP {retry_err.code} ({model_adi}) - {retry_hata}")
            return None
        except (urllib.error.URLError, TimeoutError) as retry_err:
            logger.warning(f"[AI Vision] '{model_adi}' parametresiz tekrar denemesi başarısız: {retry_err}")
            return None

    def _http_hatasi_coz(self, http_err, model_adi, payload, headers, config_mgr, baslangic_zamani, toplam_butce):
        hata_metni = http_err.read().decode('utf-8', errors='ignore')
        if http_err.code in (404, 410):
            logger.warning(f"[AI Vision] '{model_adi}' modeli bulunamadı/emekli edilmiş (HTTP {http_err.code}).")
            return "not_found", None
        if http_err.code in (429, 503):
            sebep = "hız/kota aşımı (HTTP 429)" if http_err.code == 429 else "sunucu aşırı yoğunluğu (HTTP 503)"
            logger.warning(f"[AI Vision] '{model_adi}' {sebep} nedeniyle yanıt veremedi. Sıradaki model deneniyor...")
            return "next_model", None

        # Sadece thinking ayarının reddedildiğini belirten bir 400, model başına
        # kalıcı olarak önbelleğe alınır. Diğer 400'ler ikinci bir istek göndermez.
        thinking_gonderildi = 'thinkingConfig' in payload.get('generationConfig', {})
        if http_err.code == 400 and thinking_gonderildi and 'thinking' in hata_metni.lower():
            res = self._thinking_hatasi_tekrar_dene(
                model_adi, payload, headers, config_mgr, baslangic_zamani, toplam_butce
            )
            return ("ok", res) if res is not None else ("abort", None)

        logger.error(f"[AI Vision API Hatası]: HTTP {http_err.code} ({model_adi}) - {hata_metni}")
        return "abort", None

    def _tek_model_dene(self, model_adi, b64_data, headers, config_mgr, baslangic_zamani, toplam_butce):
        kalan_butce = toplam_butce - (time.monotonic() - baslangic_zamani)
        cagri_timeout = min(float(config_mgr.gemini_timeout), max(0.1, kalan_butce))
        payload = self._payload_olustur(b64_data, model_adi, config_mgr)
        try:
            return "ok", self._model_cagrisi(model_adi, payload, headers, cagri_timeout)
        except urllib.error.HTTPError as http_err:
            return self._http_hatasi_coz(
                http_err, model_adi, payload, headers, config_mgr, baslangic_zamani, toplam_butce
            )
        except (urllib.error.URLError, TimeoutError) as net_err:
            is_timeout = (
                isinstance(net_err, TimeoutError)
                or isinstance(getattr(net_err, 'reason', None), TimeoutError)
                or "timed out" in str(net_err).lower()
            )
            if is_timeout:
                logger.warning(f"[AI Vision] '{model_adi}' {cagri_timeout:.1f}s zaman aşımına uğradı. Sıradaki model deneniyor...")
                return "next_model", None
            logger.warning(f"[AI Vision Ağ Hatası] '{model_adi}': {net_err}")
            return "abort", None

    @staticmethod
    def _yanittan_metin_cikar(res):
        if res and 'candidates' in res and res['candidates']:
            return gemini_metin_ayristir(res['candidates'][0])
        return None

    @staticmethod
    def _model_yedegini_kalici_yap(m_adi, model_404_aldi, config_mgr):
        if model_404_aldi and m_adi != config_mgr.gemini_model:
            logger.info(f">> [Model Otomatik Güncellendi] Eski model kapandığı için yeni varsayılan model: {m_adi}")
            config_mgr.gemini_model = m_adi
            config_mgr.kaydet()

    def tani(self, kirpilmis_resim, config_mgr):
        if not config_mgr.gemini_api_key or not config_mgr.ai_modu_aktif or not getattr(config_mgr, 'ai_onay_verildi', False):
            return None

        try:
            b64_data = self._gorsel_hazirla(kirpilmis_resim)
            headers = {'Content-Type': 'application/json', 'X-goog-api-key': config_mgr.gemini_api_key}
            denenecek_modeller = [config_mgr.gemini_model] + [
                m for m in config_mgr.model_adaylari if m != config_mgr.gemini_model
            ]
            model_404_aldi = False
            baslangic_zamani = time.monotonic()
            toplam_butce = getattr(config_mgr, 'gemini_toplam_butce', 8.0)

            for index, m_adi in enumerate(denenecek_modeller):
                if index > 0 and (toplam_butce - (time.monotonic() - baslangic_zamani)) <= 0.2:
                    logger.warning(f"[AI Vision] Toplam {toplam_butce}s süre bütçesi doldu. Yerel Windows Ink motoruna geçiliyor...")
                    break
                durum, res = self._tek_model_dene(
                    m_adi, b64_data, headers, config_mgr, baslangic_zamani, toplam_butce
                )
                if durum in ("not_found", "next_model"):
                    model_404_aldi = model_404_aldi or (durum == "not_found" and m_adi == config_mgr.gemini_model)
                    continue
                if durum == "abort":
                    return None
                txt = self._yanittan_metin_cikar(res)
                if txt:
                    self._model_yedegini_kalici_yap(m_adi, model_404_aldi, config_mgr)
                    return txt
        except Exception as e:
            logger.warning(f"[Vision AI Hızlı Geçiş]: ({e}), yerel motora aktarılıyor...")
        return None


class RecognitionEngine:
    """Windows Ink ve Gemini Vision'ı koordine eden Hibrit Tanıma Motoru."""

    def __init__(self):
        self.windows_ink = WindowsInkRecognizer()
        self.gemini_vision = GeminiVisionRecognizer()

    def recognize(self, stroke_container, kirpilmis_pil_resim, config_mgr):
        metin = None
        ai_onay = getattr(config_mgr, 'ai_onay_verildi', False)
        if config_mgr.ai_modu_aktif and config_mgr.gemini_api_key and ai_onay:
            logger.info(f"[AI Vision] {config_mgr.gemini_model} modeli ile taranıyor...")
            metin = self.gemini_vision.tani(kirpilmis_pil_resim, config_mgr)
            if metin:
                logger.info(f">> [AI Vision Başarılı] ({len(metin)} karakter tanındı)")
            else:
                logger.info(">> [AI Fallback] Çevrimdışı yerel motora geçiliyor...")
        if not metin:
            logger.info("[Windows Ink (Offline)] Yerel motor ile el yazısı tanınıyor...")
            turkce_sezgi = bool(getattr(config_mgr, 'ink_turkce_sezgisi_aktif', False))
            metin = self.windows_ink.recognize(stroke_container, turkce_sezgi=turkce_sezgi)
        return metin
