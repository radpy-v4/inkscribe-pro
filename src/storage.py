import json
import os
import re
import time
from .config import APP_DIR, logger


def metin_ekleme_bicimlendir(metin, aktif_defter_adi, gecen_sure, saat_str="12:00", dosya_sonu=None):
    """Format recognition output according to the active notebook's conventions."""
    is_todo = (aktif_defter_adi == "Yapılacaklar")
    acik_todo = metin.startswith(("[ ]", "[x]", "- [ ]"))
    is_bullet = bool(re.match(r"^(\d+[.)]\s+|-\s+|[•*])", metin)) or metin.lower().startswith("madde ")

    if dosya_sonu is not None:
        satir_basi = dosya_sonu in ("\n", "\r")
        if is_todo:
            if satir_basi:
                return metin if acik_todo or is_bullet else f"[ ] {metin}"
            if acik_todo or is_bullet:
                return f"\n{metin}"
            if gecen_sure > 180:
                return f"\n[ ] {metin}"
            return metin if metin.startswith((".", ",", "!", "?", ":", ";")) else f" {metin}"
        if is_bullet:
            return metin if satir_basi else f"\n{metin}"
        if gecen_sure > 60:
            return f"[{saat_str}] {metin}" if satir_basi else f"\n\n[{saat_str}] {metin}"
        if metin.startswith((".", ",", "!", "?", ":", ";")):
            return metin
        return metin if satir_basi else f" {metin}"

    if is_todo and not acik_todo and not is_bullet:
        return f"\n[ ] {metin}"
    if is_bullet:
        return f"\n{metin}"
    if gecen_sure > 60:
        return f"\n\n[{saat_str}] {metin}"
    return metin if metin.startswith((".", ",", "!", "?", ":", ";")) else f" {metin}"


def _dosya_adi_temizle(ad):
    """Convert a display notebook title into a safe ASCII/Unicode .txt filename."""
    temiz = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", ad.strip())
    temiz = temiz.replace("..", "").strip(". ")
    slug = re.sub(r"\s+", "_", temiz.lower())
    if not slug:
        return ""
    return slug if slug.endswith(".txt") else f"{slug}.txt"


_WINDOWS_RESERVED_NAMES = frozenset({
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
})


def eskiz_dosya_adi_temizle(ham_ad, max_uzunluk=50, varsayilan="eskiz"):
    """Replace Windows-invalid filename chars and whitespace with '-' first, then truncate length."""
    temiz = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", str(ham_ad or ""))
    temiz = temiz.replace("..", "-")
    temiz = re.sub(r"[\s-]+", "-", temiz).strip(" .-")
    if max_uzunluk and max_uzunluk > 0:
        temiz = temiz[:int(max_uzunluk)].rstrip(" .-")
    if not temiz or temiz.upper() in _WINDOWS_RESERVED_NAMES:
        return varsayilan
    return temiz


def en_yakin_basligi_bul(dosya_yolu, varsayilan_ad="eskiz"):
    """Find the nearest (most recent) Markdown '#' heading in a local notebook tail."""
    if not dosya_yolu or not os.path.exists(dosya_yolu):
        return varsayilan_ad
    try:
        with open(dosya_yolu, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - 64 * 1024), os.SEEK_SET)
            lines = f.read().decode("utf-8", errors="replace").splitlines()
        for line in reversed(lines):
            m = re.match(r"^#{1,6}\s+(.+?)\s*#*$", line.strip())
            if m and m.group(1).strip():
                return m.group(1).strip()
    except Exception:
        pass
    return varsayilan_ad


def benzersiz_png_yolu_uret(hedef_dizin, kok_ad, zaman_damgasi=None):
    """Create a collision-free PNG path in `hedef_dizin` and return (full_path, filename)."""
    os.makedirs(hedef_dizin, exist_ok=True)
    ts = zaman_damgasi or time.strftime("%Y%m%d_%H%M%S")
    temiz_kok = eskiz_dosya_adi_temizle(kok_ad)
    dosya_adi = f"{temiz_kok}-{ts}.png"
    tam_yol = os.path.join(hedef_dizin, dosya_adi)
    sayac = 2
    while os.path.exists(tam_yol):
        dosya_adi = f"{temiz_kok}-{ts}-{sayac}.png"
        tam_yol = os.path.join(hedef_dizin, dosya_adi)
        sayac += 1
    return tam_yol, dosya_adi


def goreceli_markdown_baglantisi_olustur(alt_metin, tam_dosya_yolu, referans_dizin, rel_yol_override=None):
    """Build a portable relative Markdown image link `![alt](rel/path.png)`."""
    safe_alt = re.sub(r"[\[\]\r\n]", " ", str(alt_metin or "eskiz")).strip() or "eskiz"
    if rel_yol_override is not None:
        rel_posix = str(rel_yol_override).replace("\\", "/")
    else:
        try:
            rel = os.path.relpath(tam_dosya_yolu, referans_dizin)
        except ValueError:
            rel = os.path.basename(tam_dosya_yolu)
        rel_posix = rel.replace("\\", "/")
    return f"![{safe_alt}]({rel_posix})"


class NotebookManager:
    """Manage built-in and user-created text notebooks and note-file operations."""

    _VARSAYILANLAR = (
        ("Genel", "notlar.txt"),
        ("Ders Notları", "ders_notlari.txt"),
        ("Yapılacaklar", "yapilacaklar.txt"),
        ("Fikirler", "fikirler.txt"),
    )

    def __init__(self, app_dir=APP_DIR):
        self.app_dir = app_dir
        self.defterler_dizini = os.path.join(self.app_dir, "defterler")
        try:
            os.makedirs(self.defterler_dizini, exist_ok=True)
        except Exception as e:
            logger.warning(f"[Storage] defterler dizini oluşturulamadı ({e}), app_dir kullanılacak.")
            self.defterler_dizini = self.app_dir

        self._meta_dosyasi = os.path.join(self.defterler_dizini, ".defterler.json")
        self.defterler = [
            (ad, os.path.join(self.defterler_dizini, dosya))
            for ad, dosya in self._VARSAYILANLAR
        ]
        self._eski_dosyalari_tasi()
        self._ozel_defterleri_yukle()
        self.aktif_defter_index = 0
        self.son_kayit_zamani = None
        self.son_kayit_tarihi = self._dosyadaki_son_tarihi_bul(self.aktif_defter_dosyasi)

    def _ozel_defterleri_yukle(self):
        mevcut_dosyalar = {os.path.basename(yol).lower() for _, yol in self.defterler}
        kayitli_basliklar = {}
        if os.path.exists(self._meta_dosyasi):
            try:
                with open(self._meta_dosyasi, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict) and item.get("ad") and item.get("dosya"):
                            dosya_adi = os.path.basename(str(item["dosya"]))
                            kayitli_basliklar[dosya_adi.lower()] = str(item["ad"])
                            if dosya_adi.lower() not in mevcut_dosyalar:
                                self.defterler.append((str(item["ad"]), os.path.join(self.defterler_dizini, dosya_adi)))
                                mevcut_dosyalar.add(dosya_adi.lower())
            except Exception as e:
                logger.warning(f"[Storage] Özel defter meta verisi okunamadı: {e}")

        # Klasöre elle eklenmiş diğer .txt defterlerini de keşfet
        try:
            for entry in sorted(os.listdir(self.defterler_dizini)):
                lower = entry.lower()
                if not lower.endswith(".txt") or lower in mevcut_dosyalar:
                    continue
                tam_yol = os.path.join(self.defterler_dizini, entry)
                if os.path.isfile(tam_yol):
                    baslik = kayitli_basliklar.get(lower) or os.path.splitext(entry)[0].replace("_", " ").title()
                    self.defterler.append((baslik, tam_yol))
                    mevcut_dosyalar.add(lower)
        except Exception:
            pass

    def _ozel_defterleri_kaydet(self):
        varsayilan_adlar = {dosya.lower() for _, dosya in self._VARSAYILANLAR}
        ozeller = [
            {"ad": ad, "dosya": os.path.basename(yol)}
            for ad, yol in self.defterler
            if os.path.basename(yol).lower() not in varsayilan_adlar
        ]
        try:
            with open(self._meta_dosyasi, "w", encoding="utf-8") as f:
                json.dump(ozeller, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.warning(f"[Storage] Özel defter meta verisi yazılamadı: {e}")

    def yeni_defter_olustur(self, defter_adi):
        """Yeni bir özel defter oluşturur (veya varsa seçer) ve dizin indeksini döner."""
        temiz_ad = (defter_adi or "").strip()
        if not temiz_ad:
            raise ValueError("Defter adı boş olamaz.")

        for idx, (mevcut_ad, _) in enumerate(self.defterler):
            if mevcut_ad.lower() == temiz_ad.lower():
                self.defter_sec(idx)
                return idx

        dosya_adi = _dosya_adi_temizle(temiz_ad)
        if not dosya_adi:
            raise ValueError("Geçerli bir defter dosya adı üretilemedi.")

        hedef_yol = os.path.join(self.defterler_dizini, dosya_adi)
        for idx, (_, mevcut_yol) in enumerate(self.defterler):
            if os.path.abspath(mevcut_yol).lower() == os.path.abspath(hedef_yol).lower():
                self.defter_sec(idx)
                return idx

        if not os.path.exists(hedef_yol):
            with open(hedef_yol, "w", encoding="utf-8") as f:
                f.write(f"# InkScribe Pro - {temiz_ad}\n\n")

        self.defterler.append((temiz_ad, hedef_yol))
        self._ozel_defterleri_kaydet()
        yeni_index = len(self.defterler) - 1
        self.defter_sec(yeni_index)
        logger.info(f">> [Yeni Defter] '{temiz_ad}' oluşturuldu ({hedef_yol}).")
        return yeni_index

    def _eski_dosyalari_tasi(self):
        if self.defterler_dizini == self.app_dir:
            return
        import shutil
        for _, hedef_yol in self.defterler:
            eski_yol = os.path.join(self.app_dir, os.path.basename(hedef_yol))
            if os.path.exists(eski_yol) and os.path.abspath(eski_yol) != os.path.abspath(hedef_yol):
                try:
                    if not os.path.exists(hedef_yol) or (os.path.getsize(eski_yol) > 0 and os.path.getsize(hedef_yol) == 0):
                        shutil.move(eski_yol, hedef_yol)
                        logger.info(f">> [Defter Taşıma] '{os.path.basename(hedef_yol)}' -> defterler/ klasörüne taşındı.")
                except Exception as e:
                    logger.warning(f"[Defter Taşıma Uyarısı] '{os.path.basename(hedef_yol)}' taşınamadı: {e}")

    def _dosyadaki_son_tarihi_bul(self, dosya_yolu):
        if not os.path.exists(dosya_yolu):
            return ""
        try:
            with open(dosya_yolu, "rb") as f:
                f.seek(0, os.SEEK_END)
                size = f.tell()
                f.seek(max(0, size - 64 * 1024), os.SEEK_SET)
                lines = f.read().decode("utf-8", errors="replace").splitlines()
            for line in reversed(lines):
                line = line.strip()
                if line.startswith("--- ") and line.endswith(" ---"):
                    parts = line.replace("-", "").strip().split(".")
                    if len(parts) == 3:
                        return f"{parts[2]}-{parts[1]}-{parts[0]}"
        except Exception:
            pass
        return ""

    @property
    def aktif_defter_adi(self):
        return self.defterler[self.aktif_defter_index][0]

    @property
    def aktif_defter_dosyasi(self):
        return self.defterler[self.aktif_defter_index][1]

    def defter_sec(self, index):
        if 0 <= index < len(self.defterler):
            self.aktif_defter_index = index
            self.son_kayit_zamani = None
            self.son_kayit_tarihi = self._dosyadaki_son_tarihi_bul(self.aktif_defter_dosyasi)
            logger.info(f">> [Defter] Aktif: {self.aktif_defter_adi}")

    def son_satirlari_oku(self, satir_sayisi=2):
        """Read a bounded tail of the notebook instead of scanning the whole file."""
        if satir_sayisi <= 0:
            return []
        path = self.aktif_defter_dosyasi
        if not os.path.exists(path):
            return []
        try:
            with open(path, "rb") as f:
                f.seek(0, os.SEEK_END)
                size = f.tell()
                f.seek(max(0, size - 64 * 1024), os.SEEK_SET)
                data = f.read().decode("utf-8", errors="replace")
            lines = [line.strip() for line in data.splitlines()
                     if line.strip() and not line.startswith("#") and not line.startswith("---")]
            return lines[-satir_sayisi:]
        except Exception as e:
            logger.error(f"Defter okuma hatası: {e}")
            return []

    def _dosya_sonu_karakteri(self, dosya_yolu):
        if not os.path.exists(dosya_yolu) or os.path.getsize(dosya_yolu) == 0:
            return "\n"
        try:
            with open(dosya_yolu, "rb") as f:
                f.seek(-1, os.SEEK_END)
                return f.read(1).decode("utf-8", errors="ignore")
        except Exception:
            return ""

    def yeni_satir_ekle(self):
        try:
            with open(self.aktif_defter_dosyasi, "a", encoding="utf-8") as f:
                f.write("\n")
            self.son_kayit_zamani = time.monotonic()
            logger.info(f">> [Dosya] Alt satıra geçildi: '{self.aktif_defter_dosyasi}'")
        except Exception as e:
            logger.error(f"[Satır Ekleme Hatası]: {e}")

    def _deftere_yaz(self, icerik_uretici, log_mesaji, hata_etiketi):
        try:
            path = self.aktif_defter_dosyasi
            now = time.monotonic()
            today = time.strftime("%Y-%m-%d")
            clock = time.strftime("%H:%M")
            elapsed = (now - self.son_kayit_zamani) if self.son_kayit_zamani is not None else 9999
            file_exists = os.path.exists(path) and os.path.getsize(path) > 0
            last_char = self._dosya_sonu_karakteri(path)
            yeni_gun = (today != self.son_kayit_tarihi) or not file_exists
            with open(path, "a", encoding="utf-8") as f:
                f.write(icerik_uretici(yeni_gun, file_exists, clock, elapsed, last_char))
            self.son_kayit_zamani = now
            self.son_kayit_tarihi = today
            logger.info(log_mesaji)
        except Exception as e:
            logger.error(f"[{hata_etiketi}]: {e}")

    def metin_kaydet(self, metin):
        def _icerik(yeni_gun, file_exists, clock, elapsed, last_char):
            if yeni_gun:
                date_str = time.strftime("%d.%m.%Y")
                header = f"# InkScribe Pro - {self.aktif_defter_adi}\n\n" if not file_exists else ""
                separator = f"{header}--- {date_str} ---\n[{clock}] " if not file_exists else f"\n\n--- {date_str} ---\n[{clock}] "
                is_todo = self.aktif_defter_adi == "Yapılacaklar"
                content = f"[ ] {metin}" if is_todo and not metin.startswith(("[ ]", "[x]", "- [ ]")) else metin
                return separator + content
            return metin_ekleme_bicimlendir(metin, self.aktif_defter_adi, elapsed, clock, dosya_sonu=last_char)

        self._deftere_yaz(
            _icerik,
            f">> [Dosya] '{self.aktif_defter_adi}' defterine kaydedildi.",
            "Dosya Kayıt Hatası",
        )

    def eskiz_kaydet(self, md_baglantisi):
        """Append a Markdown image link (`![...](...)`) on its own line without altering plain-text formatting."""
        def _icerik(yeni_gun, file_exists, clock, _elapsed, last_char):
            if yeni_gun:
                date_str = time.strftime("%d.%m.%Y")
                header = f"# InkScribe Pro - {self.aktif_defter_adi}\n\n" if not file_exists else ""
                prefix = f"{header}--- {date_str} ---\n[{clock}]\n" if not file_exists else f"\n\n--- {date_str} ---\n[{clock}]\n"
                return prefix + md_baglantisi + "\n"
            prefix = "" if last_char in ("\n", "\r") else "\n"
            return prefix + md_baglantisi + "\n"

        self._deftere_yaz(
            _icerik,
            f">> [Eskiz] '{self.aktif_defter_adi}' defterine eklendi: {md_baglantisi}",
            "Eskiz Kayıt Hatası",
        )

    def notlar_dosyasini_ac(self):
        path = self.aktif_defter_dosyasi
        try:
            if not os.path.exists(path):
                with open(path, "w", encoding="utf-8") as f:
                    f.write(f"# InkScribe Pro - {self.aktif_defter_adi}\n\n")
            os.startfile(path)
        except Exception as e:
            logger.error(f"Dosya açılamadı: {e}")

    def defterler_klasorunu_ac(self):
        try:
            os.makedirs(self.defterler_dizini, exist_ok=True)
            os.startfile(self.defterler_dizini)
            logger.info(f">> [Klasör] Defterler dizini açıldı: {self.defterler_dizini}")
        except Exception as e:
            logger.error(f"Defterler klasörü açılamadı: {e}")
