import os
import sys
import json
import logging
from logging.handlers import RotatingFileHandler
try:
    import winreg
except ImportError:
    winreg = None
import threading

try:
    import keyring
except ImportError:
    keyring = None

def get_user_data_dir():
    """
    Kullanıcı verileri için kalıcı dizin:
    PyInstaller Standalone (.exe) modunda %APPDATA%\\InkScribePro kullanılır
    (geçici _MEIPASS dizinindeki veri kaybını önler).
    Geliştirme / kaynak kod ortamında repo kök dizini kullanılır.
    """
    if getattr(sys, 'frozen', False):
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        data_dir = os.path.join(base, "InkScribePro")
    else:
        data_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.makedirs(data_dir, exist_ok=True)
    return data_dir

APP_DIR = get_user_data_dir()
DEBUG_KAYDET = False
REG_STARTUP_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
REG_APP_NAME = "InkScribePro"

logger = logging.getLogger("InkScribePro")
if not logger.handlers:
    logger.addHandler(logging.NullHandler())

def _global_excepthook(exc_type, exc_value, exc_traceback):
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
    logger.critical("Kritik Yakalanmamış İstisna (Global):", exc_info=(exc_type, exc_value, exc_traceback))

def _threading_excepthook(args):
    logger.critical(f"Kritik Thread İstisnası [{args.thread.name}]:", exc_info=(args.exc_type, args.exc_value, args.exc_traceback))

def setup_logging(app_dir=None):
    """Loglama ve pythonw excepthook yapılandırmasını yalnızca uygulama başlatılırken kurar."""
    target_dir = app_dir or APP_DIR
    log_dosyasi = os.path.join(target_dir, "not_alici.log")
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

    # 1. Dosya Loglayıcısı: Yalnızca WARNING ve ERROR seviyelerini kaydeder, üst sınır 128 KB
    handlers = []
    try:
        file_handler = RotatingFileHandler(
            log_dosyasi, maxBytes=128 * 1024, backupCount=1, encoding="utf-8"
        )
        file_handler.setLevel(logging.WARNING)
        file_handler.setFormatter(formatter)
        handlers.append(file_handler)
    except OSError:
        pass

    # 2. Konsol Loglayıcısı: Konsol açıksa geliştirici akışını görmek için INFO düzeyinde yazar
    if sys.stdout is not None:
        try:
            if hasattr(sys.stdout, 'reconfigure'):
                sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
        stream_handler = logging.StreamHandler(sys.stdout)
        stream_handler.setLevel(logging.INFO)
        stream_handler.setFormatter(formatter)
        handlers.append(stream_handler)

    logging.basicConfig(
        level=logging.INFO,
        handlers=handlers,
        force=True
    )

    sys.excepthook = _global_excepthook
    if hasattr(threading, 'excepthook'):
        threading.excepthook = _threading_excepthook


class ConfigManager:
    """Yapılandırma ayarlarını, API modellerini ve Windows başlangıç kaydını yönetir."""

    def __init__(self, app_dir=APP_DIR):
        self.app_dir = app_dir
        self.config_dosyasi = os.path.join(self.app_dir, "config.json")
        self._lock = threading.Lock()
        self.env_api_key = os.environ.get("GEMINI_API_KEY", "")
        self.gemini_api_key = self.env_api_key
        self.api_key_env_den_mi = bool(self.env_api_key)
        self._dosyadaki_api_key = ""
        self._keyring_servisi = "InkScribePro"
        self._keyring_kullanici = "gemini_api_key"
        self.keyring_status = "hazir" if keyring else "modul-yok"
        self.keyring_hata = "" if keyring else "Python keyring modulu bulunamadi."
        if not self.gemini_api_key and keyring:
            try:
                self.gemini_api_key = keyring.get_password(
                    self._keyring_servisi, self._keyring_kullanici
                ) or ""
            except Exception as e:
                self.keyring_status = "hata"
                self.keyring_hata = str(e)
                logger.warning(f"[Credential] Gemini API anahtarı güvenli depodan okunamadı: {e}")

        # Gemini model adayları, zaman aşımı ve varsayılan aktif model
        self.model_adaylari = ["gemini-2.5-flash-lite", "gemini-2.5-flash"]
        self.gemini_model = "gemini-2.5-flash-lite"
        self.gemini_timeout = 3.5
        self.gemini_toplam_butce = 6.0  # Tüm modeller için maksimum toplam bekleme süresi
        self.ai_modu_aktif = True
        self.ai_onay_verildi = False
        self.ai_consent_gosterildi = False
        self.titreme_filtresi_aktif = True
        self.basinc_duyarliligi_aktif = True    # QTabletEvent basınç duyarlı kalınlık + WinRT InkPoint basıncı
        self.min_basinc_esigi = 0.05            # Hafif kazara dokunuşları / hayalet çizgileri süzer
        self.palm_rejection_aktif = True        # Kalem aktifken dokunmatik/avuç içi olaylarını yoksay
        self.ink_turkce_sezgisi_aktif = False   # Varsayılan kapalı ('sis' -> 'şiş' yanlış pozitiflerini önlemek için)
        self.navigasyon_jestleri_aktif = False  # Varsayılan kapalı (el yazısı harfleriyle karışmaması için)
        self.karalama_silme_aktif = True        # Karalama ile silme (güvenli jest)
        self.hotkey_toggle = "<ctrl>+<alt>+n"
        self.hotkey_fullscreen = "<ctrl>+<alt>+m"
        self.hotkey_output_mode = "<ctrl>+<alt>+o"
        self.hold_to_draw_key = "ctrl+shift"
        self.onboarding_gosterildi = False
        self.cikis_hedefi = "cift"  # "cift", "ekran", "txt"
        self.bekleme_suresi = 2.5  # saniye cinsinden yazma sonrası otomatik aktarım gecikmesi (rahat yazım için)
        self.pad_x = None
        self.pad_y = None
        self.pad_genislik = None
        self.pad_yukseklik = None
        self.bubble_x = None
        self.bubble_y = None
        self.pad_opaklik = 0.85
        self.tam_ekran_opaklik = 0.36
        self.hayalet_tuval_aktif = True
        self.pad_kilitli = False
        self.ui_dili = "auto"      # "auto", "tr", "en", veya kullanıcı locales/<kod>.json
        self.tanima_dili = "auto"  # "auto", "tr", "en", "de", "fr", ... veya Windows Ink motor adı
        self.thinking_desteklemeyenler = set()
        self._notes_dir = self.app_dir
        self.attachments_dir = ""
        self.notes_dir_fallback_olustu = False
        self._cached_notes_dir = self.app_dir

        self.yukle()

    def _dogrula_ve_coz_notes_dir(self, val):
        s = (val or "").strip()
        if not s or s == self.app_dir:
            self.notes_dir_fallback_olustu = False
            return self.app_dir

        expanded = os.path.abspath(os.path.expanduser(s))
        try:
            os.makedirs(expanded, exist_ok=True)
            test_file = os.path.join(expanded, ".inkscribe_write_test")
            with open(test_file, "w", encoding="utf-8") as f:
                f.write("ok")
            os.remove(test_file)
            self.notes_dir_fallback_olustu = False
            return expanded
        except Exception as e:
            logger.warning(f"[Config] notes_dir '{val}' erişilemez veya yazılamaz ({e}). '{self.app_dir}' dizinine dönülüyor.")
            self.notes_dir_fallback_olustu = True
            return self.app_dir

    @property
    def notes_dir(self):
        return self._cached_notes_dir

    @notes_dir.setter
    def notes_dir(self, val):
        self._notes_dir = val
        self._cached_notes_dir = self._dogrula_ve_coz_notes_dir(val)

    def yukle(self):
        with self._lock:
            try:
                if os.path.exists(self.config_dosyasi):
                    with open(self.config_dosyasi, "r", encoding="utf-8") as f:
                        cfg = json.load(f)
                        self._dosyadaki_api_key = cfg.get("gemini_api_key", "")
                        if not self.env_api_key and not self.gemini_api_key:
                            self.gemini_api_key = self._dosyadaki_api_key

                        if "model_adaylari" in cfg and isinstance(cfg["model_adaylari"], list) and cfg["model_adaylari"]:
                            self.model_adaylari = cfg["model_adaylari"]

                        self.gemini_timeout = float(cfg.get("gemini_timeout", self.gemini_timeout))
                        self.gemini_toplam_butce = float(cfg.get("gemini_toplam_butce", self.gemini_toplam_butce))
                        self._notes_dir = cfg.get("notes_dir", self.app_dir)
                        self._cached_notes_dir = self._dogrula_ve_coz_notes_dir(self._notes_dir)
                        self.attachments_dir = str(cfg.get("attachments_dir", self.attachments_dir) or "").strip()

                        self.hotkey_toggle = cfg.get("hotkey_toggle", self.hotkey_toggle)
                        self.hotkey_fullscreen = cfg.get("hotkey_fullscreen", self.hotkey_fullscreen)
                        self.hotkey_output_mode = cfg.get("hotkey_output_mode", self.hotkey_output_mode)
                        self.hold_to_draw_key = str(cfg.get("hold_to_draw_key", self.hold_to_draw_key) or "").strip()
                        self.onboarding_gosterildi = bool(cfg.get("onboarding_gosterildi", False))
                        hedef = cfg.get("cikis_hedefi", self.cikis_hedefi)
                        self.cikis_hedefi = hedef if hedef in ("cift", "ekran", "txt") else "cift"
                        self.bekleme_suresi = float(cfg.get("bekleme_suresi", self.bekleme_suresi))
                        self.ai_onay_verildi = bool(cfg.get("ai_onay_verildi", self.ai_onay_verildi))
                        self.ai_consent_gosterildi = cfg.get("ai_consent_gosterildi", self.ai_consent_gosterildi)
                        self.titreme_filtresi_aktif = bool(cfg.get("titreme_filtresi_aktif", self.titreme_filtresi_aktif))
                        self.basinc_duyarliligi_aktif = bool(cfg.get("basinc_duyarliligi_aktif", self.basinc_duyarliligi_aktif))
                        try:
                            self.min_basinc_esigi = max(0.0, min(0.5, float(cfg.get("min_basinc_esigi", self.min_basinc_esigi))))
                        except (TypeError, ValueError):
                            self.min_basinc_esigi = 0.05
                        self.palm_rejection_aktif = bool(cfg.get("palm_rejection_aktif", self.palm_rejection_aktif))
                        self.ink_turkce_sezgisi_aktif = bool(cfg.get("ink_turkce_sezgisi_aktif", self.ink_turkce_sezgisi_aktif))
                        self.navigasyon_jestleri_aktif = bool(cfg.get("navigasyon_jestleri_aktif", self.navigasyon_jestleri_aktif))
                        self.karalama_silme_aktif = bool(cfg.get("karalama_silme_aktif", self.karalama_silme_aktif))
                        for geo_attr in ("pad_x", "pad_y", "pad_genislik", "pad_yukseklik", "bubble_x", "bubble_y"):
                            raw_val = cfg.get(geo_attr, getattr(self, geo_attr))
                            setattr(self, geo_attr, int(raw_val) if isinstance(raw_val, (int, float)) else None)
                        try:
                            self.pad_opaklik = max(0.15, min(1.0, float(cfg.get("pad_opaklik", self.pad_opaklik))))
                        except (TypeError, ValueError):
                            self.pad_opaklik = 0.85
                        try:
                            self.tam_ekran_opaklik = max(0.10, min(1.0, float(cfg.get("tam_ekran_opaklik", self.tam_ekran_opaklik))))
                        except (TypeError, ValueError):
                            self.tam_ekran_opaklik = 0.36
                        self.hayalet_tuval_aktif = bool(cfg.get("hayalet_tuval_aktif", self.hayalet_tuval_aktif))
                        self.pad_kilitli = bool(cfg.get("pad_kilitli", self.pad_kilitli))
                        self.ui_dili = str(cfg.get("ui_dili", self.ui_dili) or "auto").strip()
                        self.tanima_dili = str(cfg.get("tanima_dili", self.tanima_dili) or "auto").strip()

                        self.gemini_model = cfg.get("gemini_model", self.gemini_model) or self.model_adaylari[0]

                        self.thinking_desteklemeyenler = set(cfg.get("thinking_desteklemeyenler", []))
                        self.ai_modu_aktif = cfg.get("ai_modu_aktif", self.ai_modu_aktif)
                        logger.info(f">> [Config] Yüklendi ({self.config_dosyasi}) - Model: {self.gemini_model} | Timeout: {self.gemini_timeout}s | Bekleme: {self.bekleme_suresi}s")
                else:
                    self._kaydet_unlocked()
            except Exception as e:
                logger.error(f"[Config Hatası]: {e}")

    def kaydet(self):
        with self._lock:
            self._kaydet_unlocked()

    def _kaydet_unlocked(self):
        """Atomik ve kilit korumalı dosya yazma (geçiçi dosya + os.replace)."""
        try:
            # Ortam değişkeni varsa dosyadaki mevcut anahtarı ezme
            kaydedilecek_key = self._dosyadaki_api_key if self.api_key_env_den_mi else self.gemini_api_key
            keyring_yazildi = False
            if keyring and not self.api_key_env_den_mi:
                try:
                    if kaydedilecek_key:
                        keyring.set_password(
                            self._keyring_servisi,
                            self._keyring_kullanici,
                            kaydedilecek_key,
                        )
                        keyring_yazildi = True
                        self.keyring_status = "hazir"
                        self.keyring_hata = ""
                        self._dosyadaki_api_key = ""
                    else:
                        try:
                            keyring.delete_password(
                                self._keyring_servisi,
                                self._keyring_kullanici,
                            )
                        except Exception:
                            pass
                        keyring_yazildi = True
                        self.keyring_status = "hazir"
                        self.keyring_hata = ""
                        self._dosyadaki_api_key = ""
                except Exception as e:
                    self.keyring_status = "hata"
                    self.keyring_hata = str(e)
                    logger.warning(f"[Credential] Gemini API anahtarı güvenli depoya yazılamadı: {e}")
                    if not self._dosyadaki_api_key and kaydedilecek_key:
                        logger.warning("[Credential] Yeni API anahtarı bu oturumda kullanılabilir, ancak güvenli depolama başarısız olduğu için diske yazılmadı.")
            elif not keyring:
                self.keyring_status = "modul-yok"
                self.keyring_hata = "Python keyring modulu bulunamadi."
            cfg = {
                # Never write a newly supplied secret in plaintext as a keyring fallback.
                # Never store a new secret in config.json.
                "gemini_api_key": (
                    "" if (
                        keyring_yazildi
                        or kaydedilecek_key != self._dosyadaki_api_key
                        or not self._dosyadaki_api_key
                    )
                    else self._dosyadaki_api_key
                ) if keyring else "",
                "gemini_model": self.gemini_model,
                "model_adaylari": self.model_adaylari,
                "gemini_timeout": self.gemini_timeout,
                "gemini_toplam_butce": self.gemini_toplam_butce,
                "notes_dir": self._notes_dir,
                "attachments_dir": self.attachments_dir,
                "cikis_hedefi": self.cikis_hedefi,
                "bekleme_suresi": self.bekleme_suresi,
                "hotkey_toggle": self.hotkey_toggle,
                "hotkey_fullscreen": self.hotkey_fullscreen,
                "hotkey_output_mode": self.hotkey_output_mode,
                "hold_to_draw_key": self.hold_to_draw_key,
                "ai_modu_aktif": self.ai_modu_aktif,
                "ai_onay_verildi": self.ai_onay_verildi,
                "ai_consent_gosterildi": self.ai_consent_gosterildi,
                "titreme_filtresi_aktif": self.titreme_filtresi_aktif,
                "basinc_duyarliligi_aktif": self.basinc_duyarliligi_aktif,
                "min_basinc_esigi": self.min_basinc_esigi,
                "palm_rejection_aktif": self.palm_rejection_aktif,
                "ink_turkce_sezgisi_aktif": self.ink_turkce_sezgisi_aktif,
                "navigasyon_jestleri_aktif": self.navigasyon_jestleri_aktif,
                "karalama_silme_aktif": self.karalama_silme_aktif,
                "pad_x": self.pad_x,
                "pad_y": self.pad_y,
                "pad_genislik": self.pad_genislik,
                "pad_yukseklik": self.pad_yukseklik,
                "bubble_x": self.bubble_x,
                "bubble_y": self.bubble_y,
                "pad_opaklik": round(float(self.pad_opaklik), 2),
                "tam_ekran_opaklik": round(float(self.tam_ekran_opaklik), 2),
                "hayalet_tuval_aktif": bool(self.hayalet_tuval_aktif),
                "pad_kilitli": bool(self.pad_kilitli),
                "ui_dili": self.ui_dili,
                "tanima_dili": self.tanima_dili,
                "onboarding_gosterildi": self.onboarding_gosterildi,
                "thinking_desteklemeyenler": sorted(list(self.thinking_desteklemeyenler)),
                "aciklama": "ai_modu_aktif true iken Gemini Vision modeli kullanılır. cikis_hedefi: 'cift' (ekran+txt), 'ekran' (sadece imleç), 'txt' (sadece defter)."
            }
            tmp_dosya = self.config_dosyasi + ".tmp"
            with open(tmp_dosya, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=4, ensure_ascii=False)
            os.replace(tmp_dosya, self.config_dosyasi)
        except Exception as e:
            logger.error(f"[Config Kayıt Hatası]: {e}")

    def baslangic_durumu_al(self):
        if not winreg:
            return False
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_STARTUP_PATH, 0, winreg.KEY_READ)
            winreg.QueryValueEx(key, REG_APP_NAME)
            winreg.CloseKey(key)
            return True
        except Exception:
            return False

    def baslangic_durumu_degistir(self, script_path=None):
        if not winreg:
            return
        mevcut = self.baslangic_durumu_al()
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_STARTUP_PATH, 0, winreg.KEY_SET_VALUE)
            if not mevcut:
                if getattr(sys, 'frozen', False):
                    cmd = f'"{sys.executable}"'
                else:
                    python_dir = os.path.dirname(sys.executable)
                    pythonw_exe = os.path.join(python_dir, "pythonw.exe")
                    if not os.path.exists(pythonw_exe):
                        pythonw_exe = sys.executable
                    if not script_path:
                        script_path = os.path.join(self.app_dir, "app.py")
                    cmd = f'"{pythonw_exe}" "{script_path}"'

                winreg.SetValueEx(key, REG_APP_NAME, 0, winreg.REG_SZ, cmd)
                logger.info(f">> [Windows Başlangıç] Eklendi: {cmd}")
            else:
                try:
                    winreg.DeleteValue(key, REG_APP_NAME)
                    logger.info(">> [Windows Başlangıç] Kaldırıldı.")
                except FileNotFoundError:
                    pass
            winreg.CloseKey(key)
        except Exception as e:
            logger.error(f"[Kayıt Defteri Hatası]: {e}")
