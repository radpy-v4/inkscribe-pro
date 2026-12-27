# InkScribe Pro — Kullanım Talimatı

Bu kılavuz, InkScribe Pro'yu grafik tablet (VEIKK, Wacom, Huion, XP-Pen vb.) veya dokunmatik ekranla en verimli şekilde kullanmanız için hazırlanmıştır.

---

## 1. Hızlı Başlangıç

1. Uygulamayı başlatın (`python app.py` veya `TabletNotAlici.exe`).
2. **Yüzen Mini Pad** açılır ve görev çubuğundaki sistem tepsisine (sağ alt) InkScribe ikonu yerleşir.
3. Yazmak istediğiniz hedef uygulamaya (Word, tarayıcı, sohbet kutusu, IDE vb.) mouse ile tıklayıp imleci yerleştirin.
4. Kaleminizle Mini Pad üzerine yazın — ayarlanan bekleme süresi (varsayılan `1.5–2.5 sn`) sonunda veya **Gönder** butonuna bastığınızda metin otomatik olarak hem hedef uygulamaya hem de aktif `.txt` defterinize aktarılır.

---

## 2. Üst ve Alt Çubuk Kontrolleri

| Kontrol | İşlev |
| :--- | :--- |
| **Defter Seçici (`Genel ▾`)** | Aktif not defterini değiştirir, yeni defter oluşturur, aktif `.txt` dosyasını veya `defterler/` klasörünü açar. |
| **Tab** | Hedef uygulamaya anında `Tab` tuşu gönderir (form alanları veya hücreler arası geçiş). |
| **AI: Açık / Kapalı** | Çevrimdışı **Windows Ink** ile çevrimiçi **Gemini Vision AI** hibrit modu arasında geçiş yapar. |
| **Gönder** | Bekleme süresini beklemeden tuvaldeki el yazısını hemen dönüştürür (tuval boşsa `Enter` basar). |
| **Eskiz (Fotoğraf İkonu)** | Tuvaldeki çizimi sıkı kırpılmış PNG olarak kaydedip taşınabilir göreceli Markdown bağlantısı (`![...](...)`) ekler. Yerel defterlerde en yakın `#` başlığını, harici uygulamalarda aktif pencere başlığı + zaman damgasını kullanır. |
| **Geri Al (↶ / `Ctrl+Z`)** | Tuvalde aktif çizim varsa son çizgiyi siler; tuval boşsa silinen/temizlenen son çizimi (son 20 kayıt) tuvale geri yükler. |
| **Temizle** | Tuvali temizler (geri alma yığınına yedeklenir). |
| **Hayalet Tuval (İmleç İkonu)** | **Açıkken:** Fiziksel mouse tıklamaları ve kaydırmaları doğrudan alttaki uygulamaya geçer; kaleminiz (relative mouse modundaki tabletler dahil) anında mürekkep yakalar. Normal mouse ile geçici çizim için **`Ctrl+Shift`** (**Hold-to-Draw**, alt çubukta yeşil rozetle gösterilir) tuşlarını basılı tutabilirsiniz. Üst ve alt çubuk her zaman tıklanabilir. **Kapalıyken:** Mouse ile de çizilebilir (manuel override). |
| **Konum Kilidi (Raptiye İkonu)** | Mini Pad'in konumunu ve boyutunu kilitler; yanlışlıkla sürüklemeyi önler (tablet alan eşlemesi kullananlar için idealdir). |
| **Ayarlar (Dişli İkonu)** | 4 sekmeli Ayarlar penceresini açar. |
| **Tam Ekran / Mini Pad** | Yüzen Mini Pad ile tam ekran saydam katman arasında geçiş yapar (`Ctrl+Alt+M`). |
| **Küçült (`X`)** | Paneli ekranda sürüklenebilir **yüzer simgeye** küçültür. Simgeye tıklayınca panel tam olarak **orijinal konumunda ve boyutunda** (yarım kalan çizimleri silmeden) geri açılır. Simgeye sağ tıklayıp **Tamamen Gizle** seçilebilir. |
| **Opaklık Kaydırıcısı (Alt Çubuk)** | Yazım alanının arka plan şeffaflığını canlı ayarlar (Mini Pad `%15–%100`, Tam Ekran `%10–%100`; her iki mod kendi ayarını hatırlar). |
| **Bekleme Süresi (Alt Çubuk)** | Otomatik aktarım gecikmesini döngüsel değiştirir (`1.5 sn` → `2.5 sn` → `3.5 sn` → `5.0 sn` → `Manuel`). |
| **Aktarım Hedefi (Alt Çubuk)** | **Çift (Ekran+TXT)**, **Sadece Ekran** veya **Sadece TXT** arasında geçiş yapar (`Ctrl+Alt+O`). |

---

## 3. Global Kısayollar ve Kalem Jestleri

### Kısayollar
- **`Ctrl + Alt + N`**: Not pedini göster / gizle (Ayarlar'dan değiştirilebilir).
- **`Ctrl + Alt + M`**: Mini Pad ↔ Tam Ekran geçişi.
- **`Ctrl + Alt + O`**: Aktarım hedefini değiştir (Çift / Ekran / TXT).
- **Tam Ekran modunda pencere içi:** `Enter` (hemen dönüştür), `Ctrl + Z` (geri al), `Esc` (gizle), `Shift + Esc` (programdan çık).

### Kalem Jestleri
- **Arka Silgi Ucu:** Kaleminizin arka silgi ucunu dokundurduğunuz vuruşlar doğrudan silinir.
- **Karalama (Scratch-out):** Yanlış yazdığınız kelimenin üzerini hızlıca ileri-geri karalayarak yalnızca o bölgedeki vuruşları temizleyebilirsiniz.
- **Gezinme Jestleri (Ayarlar → Kalem'den isteğe bağlı açılır):**
  - **Enter Kancası (`↵`) / Dikey Hızlı Çizgi:** Yeni satır ekler.
  - **Sağdan Sola Çizgi (`←`):** Son çizgiyi/çizimi geri alır.
  - **Soldan Sağa Çizgi (`→`):** Hedef uygulamaya `Tab` gönderir.

---

## 4. Ayarlar Penceresi (4 Sekme)

1. **Genel:**
   - **Arayüz Dili:** `Otomatik (Sistem Dili)`, `Türkçe`, `English` veya **`Yükle (.json)...`** butonuyla eklediğiniz özel dil paketleri.
   - **El Yazısı Tanıma Dili:** `Otomatik (Çoklu Dil)` veya bilgisayarınızda kurulu yerel Windows Ink çevrimdışı tanıyıcıları (`GetRecognizers()` ile dinamik doldurulur; eksik paketler için yönlendirici bilgi notu gösterilir).
   - **Notlar Klasörü, Ekler Klasörü (Eskiz PNG), Aktarım Hedefi ve Bekleme Süresi.**
2. **Görünüm:** Mini Pad ve Tam Ekran opaklıkları, Hayalet Tuval ve Konum Kilidi.
3. **Kalem:**
   - **Min. Kalem Basınç Eşiği:** Kalemi kaldırırken veya hafif değdirirken oluşan istenmeyen nokta/virgülleri elemek için `0.07–0.10` aralığı önerilir.
   - **Basınç Duyarlılığı, Titreme Filtresi (Adaptive Low-Pass), Avuç İçi Reddi (Palm Rejection), Gezinme Jestleri ve Türkçe Karakter Sezgisi.**
4. **AI & Kısayollar:**
   - **Gemini API Anahtarı:** Windows Kimlik Bilgisi Deposunda (`keyring`) güvenle saklanır, `config.json` içine düz metin yazılmaz.
   - **Modelleri Çek / Test Et:** API bağlantısını doğrular ve güncel Gemini modellerini listeler.
   - **Global Kısayollar ve Basılı Tutup Çiz (Hold-to-Draw) Tuşu** (varsayılan `ctrl+shift`).

---

## 5. Özel Arayüz Dili Ekleme (`.json`)

InkScribe Pro'ya Türkçe ve İngilizce dışında kendi dilinizi ekleyebilirsiniz:
1. `assets/locales/en.json` dosyasını kopyalayın ve `_meta` alanını düzenleyin:
   ```json
   {
       "_meta": { "code": "de", "name": "Deutsch" },
       "btn.send": "Senden",
       "btn.clear": "Leeren"
   }
   ```
2. **Ayarlar → Genel → Arayüz Dili → `Yükle (.json)...`** ile dosyayı seçin.
3. Eksik bırakılan anahtarlar otomatik olarak İngilizce'den tamamlanır; uygulama çökmez.

---

## 6. Sık Karşılaşılan Durumlar

- **Yönetici (Admin) olarak çalışan uygulamalara yazmıyor:** Windows güvenlik politikası (UIPI) nedeniyle standart yetkili InkScribe Pro, Yönetici yetkili pencerelere tuş gönderemez; bu durumda notunuz kaybolmadan yalnızca `.txt` defterine kaydedilir.
- **Sonda fazla virgül/nokta çıkıyor:** **Ayarlar → Kalem → Min. Kalem Basınç Eşiği** değerini `0.07–0.10` seviyesine çıkarın.
- **Mouse ile alttaki uygulamaya tıklayamıyorum:** Üst çubuktaki **Hayalet Tuval** (imleç) butonunun açık olduğundan emin olun.
- **Tablet alan eşlemesi (VEIKK/Wacom/Huion) kullanıyorum:** Paneli istediğiniz yere koyup **📌 Konum Kilidi**ni açın; ekranı boşaltmak istediğinizde `[X]` ile yüzer simgeye küçültün, simgeye tıkladığınızda panel tam eşlediğiniz koordinatta geri açılır.
