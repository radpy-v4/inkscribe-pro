<p align="center">
  <img src="assets/app_icon.png" alt="InkScribe Pro" width="96" height="96">
</p>

# InkScribe Pro

> **Windows grafik tabletleri ve dokunmatik ekranlar için hızlı, hibrit el yazısından metne not alma stüdyosu.**  
> **Windows Ink (Çevrimdışı)** ve **Google Gemini Vision (Çevrimiçi AI)** destekli — **PySide6 (Qt6)** ile geliştirilmiştir.

[🇬🇧 English README](README.md) · [📖 Kullanım Talimatı (TR)](docs/USER_GUIDE_TR.md) · [📖 User Guide (EN)](docs/USER_GUIDE.md)

[![CI & Tests](https://github.com/radpy-v4/inkscribe-pro/actions/workflows/ci.yml/badge.svg)](https://github.com/radpy-v4/inkscribe-pro/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-0078D6?style=flat&logo=windows&logoColor=white)](https://microsoft.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![UI: PySide6](https://img.shields.io/badge/UI-PySide6%20(Qt6)-41CD52?style=flat&logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![AI Supported](https://img.shields.io/badge/AI-Google%20Gemini%20Vision-4285F4?style=flat&logo=google)](https://ai.google.dev/)

---

## ✨ Öne Çıkan Özellikler

- **⚡ Hibrit Çok Dilli El Yazısı Tanıma:**
  - **Çevrimdışı (Windows Ink):** Donanım hızlandırmalı yerel tanıma (`winrt.windows.ui.input.inking`), gerçek kalem basıncı (`InkPoint`) ve sistemde kurulu Windows Ink dil paketlerinin dinamik listesi.
  - **Çevrimiçi (Google Gemini Vision AI):** Yüksek doğruluklu bulut tanıma (`gemini-2.5-flash-lite` / `gemini-2.5-flash` veya canlı çekilen modeller), çoklu dil desteği ve internet/kota sorununda kesintisiz çevrimdışı geçiş.
  - **Veri Kaybı Yok & Açık Gizlilik Onayı:** Kullanıcı onayı olmadan hiçbir çizim buluta gönderilmez; tanınamayan çizimler otomatik olarak 20 adımlı Geri Al yığınına kurtarılır.
- **🖱️ Hayalet Tuval (Mouse Geçirgen, Kalem Yakalayan) & Hold-to-Draw:**
  - Win32 Raw Input (`WM_INPUT`) + `GetRawInputDeviceInfo` + `WS_EX_TRANSPARENT` ile tüm tablet markalarında (VEIKK, Wacom, Huion, XP-Pen, Surface) relative mouse modundaki kalemleri bile fiziksel mouse'tan anlık ayırt eder.
  - Panel yerindeyken mouse ile alttaki uygulamaya tıklayıp kaydırabilir, kalemi tablete yaklaştırdığınızda veya **`Ctrl + Shift`** (**Hold-to-Draw**, alt çubukta canlı durum rozeti ile) basılı tuttuğunuzda doğrudan çizim yapabilirsiniz.
- **🖼️ Tek Tıkla Kırpılmış PNG Eskiz (`Eskiz`):**
  - Diyagram ve çizimleri sıkı kırpılmış PNG olarak kaydedip taşınabilir göreceli Markdown bağlantısı (`![...](...)`) ekler; yerel defterlerde en yakın `#` başlığını, harici uygulamalarda aktif pencere başlığı + zaman damgasını kullanır (Ayarlar'da seçilebilir **Ekler Klasörü** desteğiyle).
- **🎨 Profesyonel Koyu Arayüz & Yüzer İş Akışı:**
  - Keskin **Tabler SVG** ikon seti, özel vektör uygulama ikonu ve **canlı opaklık kaydırıcısı** (Mini Pad ve Tam Ekran için ayrı hatırlanır).
  - **Konum Kilidi** paneli tablet alan eşlemenizde sabit tutar; **`[X]`** butonu paneli sürüklenebilir **yüzer simgeye** küçültür ve tek tıkla tam orijinal konumunda geri açar.
  - Windows `WS_EX_NOACTIVATE` + `WM_MOUSEACTIVATE` → `MA_NOACTIVATE` odak koruması sayesinde arkadaki editör, tarayıcı veya sohbet kutusunun imleç/klavye odağını çalmaz.
- **🌍 Genişletilebilir Dil Desteği (TR / EN + Özel `.json`):**
  - Yerleşik **Türkçe** ve **İngilizce** arayüz, sistem dilini otomatik algılama ve Ayarlar'dan tek tıkla **özel `.json` dil paketi yükleme**.
- **✒️ Gerçek Kalem Hassasiyeti (`QTabletEvent`):**
  - Basınç duyarlı değişken kalınlıklı `#00ffcc` mürekkep, arka silgi ucu (`PointerType.Eraser`), avuç içi reddi (Palm Rejection), minimum basınç eşiği (`min_basinc_esigi`) ve hıza duyarlı titreme önleme filtresi (Adaptive Low-Pass).
- **⚙️ 4 Sekmeli Yerleşik Ayarlar & Güvenli Anahtar Deposu:**
  - **Genel**, **Görünüm**, **Kalem**, **AI & Kısayollar** sekmeleri; API anahtarının **Windows Kimlik Bilgisi Deposunda** (`keyring`) saklanması ve canlı Gemini model testi.
- **📚 Çoklu Defter (`defterler/`) & Akıllı Jestler:**
  - `Genel`, `Ders Notları`, `Yapılacaklar`, `Fikirler` ve özel defterler; karalayarak silme, isteğe bağlı Enter/Tab/Geri Al jestleri, tuş sızdırmayan Win32 `RegisterHotKey` kısayolları ve panoyu ezmeden doğrudan Unicode yazma.

---

## ⌨️ Temel Kısayollar

| Kısayol | Kapsam | İşlev |
| :--- | :--- | :--- |
| **`Ctrl + Alt + N`** | Global | Not pedini göster / gizle |
| **`Ctrl + Alt + M`** | Global | Yüzen Mini Pad ↔ Saydam Tam Ekran geçişi |
| **`Ctrl + Alt + O`** | Global | Aktarım Hedefi: **Çift (Ekran+TXT)** → **Sadece Ekran** → **Sadece TXT** |
| **`Enter` / `Ctrl + Z` / `Esc`** | Pencere İçi (Tam Ekran) | Hemen gönder / Geri al / Gizle (`Shift + Esc` ile tamamen çık) |

> 📖 Tüm buton açıklamaları, kalem jestleri, özel `.json` dil dosyası oluşturma ve sorun giderme için **[Kullanım Talimatı (docs/USER_GUIDE_TR.md)](docs/USER_GUIDE_TR.md)** dosyasına göz atın.

---

## 🚀 Hızlı Kurulum

### 1. Gereksinimler
- **İşletim Sistemi:** Windows 10 veya Windows 11
- **Python:** 3.10 veya üzeri
- **Grafik Tablet / Stylus:** VEIKK, Wacom, XP-Pen, Huion veya Windows Ink uyumlu herhangi bir cihaz (en iyi deneyim için tablet sürücüsünde **Windows Ink** seçeneğini etkinleştirin).
- *(Önerilen)* Windows el yazısı dil paketinin kurulu olduğundan emin olun (*Ayarlar → Zaman ve Dil → Dil ve Bölge → Seçenekler → El Yazısı*).

### 2. Kurulum ve Çalıştırma
```bash
git clone https://github.com/radpy-v4/inkscribe-pro.git
cd inkscribe-pro
pip install -r requirements.txt
python app.py
```
*(Arka planda konsolsuz çalıştırmak için `pythonw app.py` kullanabilirsiniz.)*

### 3. İsteğe Bağlı Gemini Vision AI Kurulumu
Üst çubuktaki veya sistem tepsisindeki **Ayarlar** penceresini açıp **AI & Kısayollar** sekmesinden [Google AI Studio](https://aistudio.google.com/) API anahtarınızı girebilir (**Windows Kimlik Bilgisi Deposuna** güvenle kaydedilir) ve **Modelleri Çek / Test Et** ile bağlantıyı doğrulayabilirsiniz. Anahtar girilmezse uygulama %100 çevrimdışı Windows Ink ile çalışır.

---

## 🧪 Testler ve Bağımsız EXE Derleme

```bash
# Birim ve güvenlik testlerini çalıştır
python -m pytest tests/ -v

# Tek dosya Windows .exe derle (önce testleri çalıştırır)
build.bat
```
*(Derlenen dosya `dist/TabletNotAlici.exe` altında oluşur; bağımsız modda kullanıcı ayarları ve notlar `%APPDATA%\InkScribePro` dizininde kalıcı olarak saklanır.)*

---

## 🏗️ Modüler Mimari

```text
inkscribe-pro/
├── app.py                   # Giriş noktası (.venv varsa otomatik kullanır)
├── src/
│   ├── ui.py                # Ana PySide6 pencere, yüzer simge ve iş akışı kontrolcüsü
│   ├── canvas.py            # QTabletEvent basınç duyarlı & silgi destekli çizim tuvali
│   ├── settings_dialog.py   # 4 sekmeli Ayarlar, dil yükleme ve canlı API testi
│   ├── tray.py              # Yerel QSystemTrayIcon ve SVG ikonlu sağ tık menüsü
│   ├── engine.py            # Hibrit RecognitionEngine (Windows Ink + Gemini Vision)
│   ├── window.py            # Win32 WS_EX_NOACTIVATE, WS_EX_TRANSPARENT & Raw Input
│   ├── hotkeys.py           # Tuş sızdırmayan Win32 RegisterHotKey (+ pynput yedeği)
│   ├── input.py             # Pencere doğrulamalı Unicode otomatik yazıcı
│   ├── filter.py            # Hıza duyarlı titreme önleme filtresi (Adaptive Low-Pass)
│   ├── gestures.py          # Karalama, Enter kancası, Geri Al ve Tab jest algoritmaları
│   ├── session.py           # StrokePoint, UndoManager, PIL & WinRT InkPoint üreticisi
│   ├── storage.py           # Çoklu defter yöneticisi (defterler/)
│   ├── config.py            # ConfigManager, keyring sırları ve kalıcı durum
│   ├── i18n.py              # Genişletilebilir JSON çeviri yöneticisi
│   └── icons.py             # HiDPI Tabler SVG ve özel uygulama ikonu yükleyici
├── assets/
│   ├── app_icon.svg/.png/.ico  # Özel InkScribe Pro vektör/PNG/EXE ikonu
│   ├── icons/               # Paketlenmiş Tabler outline SVG ikonları
│   └── locales/             # Yerleşik tr.json ve en.json dil paketleri
├── docs/
│   ├── USER_GUIDE_TR.md     # Ayrıntılı Türkçe Kullanım Talimatı
│   └── USER_GUIDE.md        # Ayrıntılı İngilizce Kullanım Kılavuzu
├── tests/                   # Donanımdan bağımsız mantık ve güvenlik testleri
├── TabletNotAlici.spec      # PyInstaller bağımsız derleme tanımı
└── config.example.json      # Örnek yapılandırma dosyası
```

---

## 🤝 Katkıda Bulunma, Güvenlik ve Lisans

- Katkılar memnuniyetle karşılanır — [CONTRIBUTING.md](CONTRIBUTING.md) ve [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) dosyalarına göz atabilirsiniz.
- Güvenlik ve gizlilik modeli: [SECURITY.md](SECURITY.md) · Sürüm geçmişi: [CHANGELOG.md](CHANGELOG.md).
- [MIT Lisansı](LICENSE) kapsamında açık kaynaklıdır.
