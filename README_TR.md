# 🖊️ InkScribe Pro (Windows İçin Hibrit El Yazısı Not Aracı)

[English Documentation](README.md)

[![CI & Tests](https://github.com/radpy-v4/inkscribe-pro/actions/workflows/ci.yml/badge.svg)](https://github.com/radpy-v4/inkscribe-pro/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-0078D6?style=flat&logo=windows&logoColor=white)](https://microsoft.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![AI Supported](https://img.shields.io/badge/AI-Google%20Gemini%20Vision-4285F4?style=flat&logo=google)](https://ai.google.dev/)

Grafik tabletler (VEIKK, Wacom, XP-Pen, Huion vb.) ve Windows dokunmatik cihazlar için geliştirilmiş; **Windows Ink (Çevrimdışı)** ve **Google Gemini Vision (Hibrit Yapay Zekâ)** motorlarını bir arada kullanan akıllı el yazısı not alma ve dönüştürme uygulaması.

---

## ✨ Öne Çıkan Özellikler

- **🤖 Hibrit El Yazısı Tanıma:**
  - **Offline (Windows Ink):** İnternet olmadan Windows'un yerel el yazısı motoruyla tanıma. Hız ve doğruluk Windows'un yüklü el yazısı dil paketine ve cihaza bağlıdır.
  - **Online (Gemini Vision AI):** Ultra hızlı ve yüksek kotalı **`gemini-3.5-flash-lite`** (~1.2 sn) ve yedek **`gemini-3-flash-preview`** modelleriyle karmaşık el yazılarını en yüksek doğrulukla çözümleme.
  - **Akıllı Fallback & Kota Koruması:** İnternet kesilirse veya model yanıt vermezse kesintisiz yerel Windows Ink motoruna otomatik düşer.
- **🛡️ Açık Gizlilik Onayı (Privacy Consent):**
  - El yazısı görüntüleri, kullanıcıdan grafik onay diyaloğu (`tkinter.messagebox.askyesno`) alınmadıkça **asla** Google sunucularına gönderilmez; onay verilene kadar uygulama %100 çevrimdışı yerel modda kalır.
- **⌨️ Doğal Kelime Boşluklu Auto-Type:**
  - Dönüştürülen her kelime aktif uygulamanıza (Word, Notion, VS Code vb.) yapıştırılırken kelime sonuna otomatik boşluk eklenir; böylece kelimeler birbirine yapışmaz, doğal daktilo gibi aralıklı yazılır.
- **🎯 Titreme Önleme & Kalem Yumuşatma Filtresi (Jitter & Tremor Filter):**
  - Düşük maliyetli grafik tabletlerdeki (VEIKK, XP-Pen, Huion vb.) sensör parazitlerini ve el titremelerini hıza duyarlı dinamik filtre (Adaptive Low-Pass) ile yok eder.
  - Yavaş yazarken küçük koordinat dalgalanmalarını süzer; hızlı vuruşlarda daha az yumuşatma uygular.
  - Çizgi görünümünü iyileştirmeyi hedefler; tanıma doğruluğu donanım, yazı biçimi ve dil paketine göre değişir.
- **💬 Canlı 2 Satır Not Önizlemesi & Çakışmasız Toast Bildirimleri:**
  - Dönüştürülen son 2 notu pedin altındaki şık şeritte anlık olarak görüntüler.
  - Defterler arasında geçiş yapıldığında ilgili defterdeki son notları otomatik olarak yükler.
  - Hatalı veya engellenen işlemlerde şık ve çakışmasız geçici uyarı kutuları (toast) gösterir.
- **🖥️ Çift Çalışma Modu & Odak Koruma:**
  - **Yüzen Mini Pad (Floating Pad):** Ekranın köşesinde modern koyu cam temalı, boyutlandırılabilir (DPI duyarlı) ve taşınabilir pratik not alanı. Windows `WS_EX_NOACTIVATE` stili sayesinde arkadaki Word, tarayıcı veya kod editörünün klavye odağını asla çalmaz.
  - **Yarı Saydam Tam Ekran (Canvas Overlay):** Tüm ekran üzerine serbestçe yazıp not alma modu.
- **↶ Akıllı Geri Al (Undo) Mekanizması:**
  - Kalemle tek tıkla basılabilen **`[↶ Geri]`** butonu ve Tam Ekran modunda **`Ctrl + Z`** kısayolu.
  - Karalama veya dikey çizgi jestleri yapıldığında yazınız çöpe gitmez; çizgi lekesi olmadan tertemiz geri çağrılabilir.
  - Hem Canvas görselini hem de yerel Windows Ink vuruşlarını (strokes) eşzamanlı geri yükler.
- **✍️ Akıllı Jestler (Gestures):**
  - **Karalama (Scratch-out):** Yazının üzerini karaladığınızda ped temizlenir (bitişik el yazısıyla karışmaması için yoğunluk korumalıdır).
  - **Dikey Hızlı Çizgi (Enter):** Doğal bir aşağı fiske hareketiyle deftere yeni satır ekler; tuvalde yazı varsa önce dönüştürür, ardından yeni satırı kuyruğa alır (Tepsiden "Otomatik Enter Tuşu" açılarak harici uygulamalara da Enter basılabilir).
- **📚 Açılır Kart ile Çoklu Defter Yönetimi (`defterler/`):**
  - Tüm notlar ana dizin yerine derli toplu olarak **`defterler/`** klasöründe saklanır (varsa eski dosyalar otomatik olarak buraya taşınır).
  - Üst çubuktaki **`[📓 Not Defteri (...) ▾]`** açılır kart butonuyla `Genel`, `Ders Notları`, `Yapılacaklar`, `Fikirler` arasında tek dokunuşla geçiş yapılır.
  - Açılır menü içerisinden **`📂 Bu Defteri Aç (.txt)`** veya doğrudan **`📁 Defterler Klasörünü Aç`** butonlarıyla dosyalara erişilebilir.
- **🛡️ Gizlilik Odaklı Loglama & Boşta İşlem Yapmama:**
  - Özel not metinleri log dosyasına asla düz metin yazılmaz; yalnızca karakter uzunluğu tutulur.
  - `RotatingFileHandler` (128 KB, sadece WARNING ve ERROR) ile dosya asla şişmez, gereksiz I/O tüketmez.
  - Tuval boşken sürekli çalışan çizim döngüsü yoktur; gerçek CPU kullanımı sisteme ve Windows'a göre değişebilir.

---

## ⌨️ Kısayol Tuşları & Kontroller

| Kısayol / Buton | Çalıştığı Mod | İşlev |
| :--- | :--- | :--- |
| **`Ctrl+Alt+N`** | Global (Her Zaman) | Not pedini göster / gizle (config.json ile özelleştirilebilir) |
| **`Ctrl+Alt+M`** | Global (Her Zaman) | Yüzen Mini Pad ile Tam Ekran modu arasında geçiş yap |
| **`Ctrl+Alt+O`** | Global (Her Zaman) | Aktarım Modu Değiştir: **Çift (Ekran+TXT)** ➔ **Sadece Ekran** ➔ **Sadece TXT** |
| **`[📓 Not Defteri ▾]`** | Mini Pad & Tam Ekran | Açılır menüyü açar; defter seçimi, aktif defteri açma veya `defterler/` klasörünü açma imkanı sunar |
| **`[↵ Gönder]` Butonu** | Mini Pad & Tam Ekran | Çizilen el yazısını beklemeden anında dönüştürüp hedefe aktarır (Boşken Enter basar) |
| **`[⏱️ Süre]` Butonu** | Mini Pad Alt Bar | Yazma bekleme süresini tek dokunuşla döngüsel değiştir (1.5s ➔ 2.5s ➔ 3.5s ➔ 5.0s ➔ Manuel) |
| **`[🎯 Çıkış]` Butonu** | Mini Pad Alt Bar & Tam Ekran | Tek tıkla aktarım hedefini değiştir (Çift / Sadece Ekran / Sadece TXT) |
| **`[↶]` Butonu** | Mini Pad & Tam Ekran | Yanlışlıkla silinen veya karalanan çizimi anında geri al |
| **`[Temizle]` Butonu** | Mini Pad & Tam Ekran | Tuvali temizle (Geri alınabilir tampona kaydeder) |
| **`[Tab ⇥]` Butonu** | Mini Pad & Tam Ekran | Aktif hedef uygulamaya anında Tab tuşu gönderir (Formlar/Hücreler arası geçiş) |
| **`Karalama Jesti`** | Stylus / Kalem Jesti | Çizimi karalayarak silip ekranı temizler (↶ butonuyla geri alınabilir) |
| **`Gezinme Jestleri`** | İsteğe Bağlı Stylus Jesti | Tepsiden açıldığında Enter (↵), Tab (→) ve Geri Al (←) jestleri kullanılabilir ('S', 'l', '1', '-' harfleriyle karışmaması için varsayılan olarak kapalıdır) |
| **`Ctrl + Z`** | Tam Ekran Modu | Son silinen çizimi geri al |
| **`Enter`** | Tam Ekran Modu | Beklemeden çizimi anında metne dönüştür |
| **`Esc`** | Tam Ekran Modu | Çizim pedini gizle |
| **`Shift + Esc`** | Tam Ekran Modu | Uygulamayı tamamen kapat |

> **ℹ️ Mini Pad Modunda Klavye Odağı:**  
> Yüzen Mini Pad, siz çizim yaparken arkadaki uygulamanızın (Word, Notion, VS Code, Tarayıcı vb.) klavye odağını kaybetmemesi ve imlecinizin yerinde kalması için Windows `WS_EX_NOACTIVATE` mimarisiyle çalışır. Bu nedenle klavye basışları (`Esc`, `Enter`, `Ctrl+Z`) arkadaki aktif uygulamanıza gider. Mini Pad'de tüm aksiyonlar doğrudan stylus/kalem ile (ekran üzerindeki `[↵ Gönder]`, `[↶]`, `[Temizle]`, `[⏱️ Süre]`, `[✕]` butonları ve el yazısıyla) yönetilir. Klavye kısayolları doğrudan klavye odağı alan **Tam Ekran** modunda etkindir.

---

## 🚀 Kurulum

### 1. Gereksinimler

- **İşletim Sistemi:** Windows 10 veya Windows 11
- **Python:** 3.10 veya üzeri
- **Grafik Tablet veya Stylus:** VEIKK, Wacom, Huion, XP-Pen veya Windows Dokunmatik/Kalem uyumlu ekranlar.
  > 💡 **Önerilen Tablet Sürücü Ayarları (VEIKK, XP-Pen, Huion, Wacom):**  
  > 1. **Windows Ink:** Sürücü panelinde **"Windows Ink"** (veya **"Windows Mürekkep"**) seçeneğini mutlaka işaretleyin (gecikmesiz ve pürüzsüz yazı altyapısı için gereklidir).  
  > 2. **Ekran Eşleme (Screen Mapping):**
  >    * **Tam Ekran Modu İçin:** "Tam Ekran (Full Screen / Ekran 1)" seçin.
  >    * ⭐ **Yüzen Mini Pad İçin Altın İpucu (Birebir Eşleme):** Sürücünün *Mapping* sekmesinde ekran alanını doğrudan Mini Pad'in bulunduğu sağ alt alana (1080p için yaklaşık `X: 1009, Y: 607, W: 875, H: 406`), tablet alanını ise **Full Tablet (%100)** olarak eşleyin. Bu sayede tabletinizin tüm fiziksel alanı sadece yazı pad'ine odaklanır; kalemi sıkıştırmadan geniş geniş, gerçek bir kağıda yazar gibi ultra konforlu yazabilirsiniz.  
  > 3. **Tablet Alanı ve Modu:** İmleç türünü **"Kalem Modu (Pen / Absolute Mode)"** olarak seçin. *(Varsa "Oranı Koru / Keep Aspect Ratio" seçeneğini açmanız 1:1 doğal çizim hissi sağlar).*
- *(Önerilen)* Windows Türkçe el yazısı dil paketinin kurulu olduğundan emin olun:
  > *Ayarlar > Zaman ve Dil > Dil ve Bölge > Türkçe > Seçenekler > **El Yazısı**.*

### 2. Projeyi Klonlayın

```bash
git clone https://github.com/radpy-v4/inkscribe-pro.git
cd inkscribe-pro
```

### 3. Bağımlılıkları Yükleyin

```bash
pip install -r requirements.txt
```

### 4. Yapılandırma (İsteğe Bağlı Gemini AI)

```bash
copy config.example.json config.json
```

`config.json` dosyasını açıp [Google AI Studio](https://aistudio.google.com/)'dan aldığınız **Gemini API anahtarınızı** ekleyebilirsiniz:

```json
{
    "gemini_api_key": "API_ANAHTARINIZ",
    "gemini_model": "gemini-3.5-flash-lite",
    "model_adaylari": [
        "gemini-3.5-flash-lite",
        "gemini-3-flash-preview"
    ],
    "gemini_timeout": 3.5,
    "ai_modu_aktif": true
}
```

*(Dilerseniz anahtarı `GEMINI_API_KEY` ortam değişkeni olarak da tanımlayabilirsiniz. Uygulama anahtarı Windows kimlik bilgisi deposunda saklamayı dener. Anahtar girilmezse sistem çevrimdışı Windows Ink motorunu kullanır.)*

---

## 🏃‍♂️ Çalıştırma

```bash
python app.py
```

*(Arka planda konsolsuz çalıştırmak için `pythonw app.py` kullanabilirsiniz).*

---

## 🧪 Testleri Çalıştırma

Donanımdan bağımsız birim ve mantık testlerini çalıştırmak için:

```bash
python -m pytest tests/ -v
```

---

## 📦 Bağımsız EXE (.exe) Olarak Derleme

Projeyi tek tıklamayla veya komut satırından derlemek için hazırlanan derleme scriptlerini kullanabilirsiniz (önce testleri çalıştırır, ardından tek dosya `.exe` üretir):

```cmd
:: Windows CMD / Çift Tıklama
build.bat
```

veya PowerShell ile:

```powershell
.\build.ps1
```

*(Doğrudan PyInstaller ile çalıştırmak isterseniz: `pyinstaller TabletNotAlici.spec`)*

Derlenen bağımsız tek parça çalıştırılabilir dosya `dist/TabletNotAlici.exe` altında oluşturulur. Standalone modda çalıştırıldığında ayarlar ve notlar `%APPDATA%\InkScribePro` klasöründe güvenle ve kalıcı olarak saklanır.

---

## 🏗️ Modüler Mimari

Proje, temiz ve sürdürülebilir bir Python modül yapısına sahiptir:

```text
TABLET_ELYAZİ/
├── src/
│   ├── __init__.py      # Paket tanımı & public API dışa aktarımları
│   ├── config.py        # ConfigManager, kalıcı ayarlar ve Windows başlangıç kaydı
│   ├── engine.py        # RecognitionEngine: Windows Ink (Offline) & Gemini Vision (Online)
│   ├── gestures.py      # Saf Karalama (Scratch-out) ve Dikey Çizgi (Enter) algoritmaları
│   ├── storage.py       # NotebookManager, çoklu defterler ve metin biçimlendirme
│   ├── tray.py          # TrayManager: Sistem tepsisi menüsü ve masaüstü bildirimleri
│   └── ui.py            # ArkaPlanNotDonusturucu: Çift modlu arayüz, çizim tuvali ve iş akışı
├── app.py               # Hafif ana giriş noktası
├── tests/
│   ├── test_logic.py    # Jest, tanıma ve depolama mantığı testleri
│   └── test_safety.py   # Güvenlik ve regresyon testleri
├── TabletNotAlici.spec  # PyInstaller derleme spesifikasyonu
└── config.json          # Kullanıcı yapılandırması
```

---

## 📄 Lisans

Bu proje [MIT Lisansı](LICENSE) kapsamında lisanslanmıştır.
