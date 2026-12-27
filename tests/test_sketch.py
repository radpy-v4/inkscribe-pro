"""Tests for one-click linked PNG sketch cropping, sanitization, and relative Markdown links."""

import os

from src.config import ConfigManager
from src.session import StrokePoint, render_cropped_strokes_to_pil
from src.storage import (
    NotebookManager,
    benzersiz_png_yolu_uret,
    en_yakin_basligi_bul,
    eskiz_dosya_adi_temizle,
    goreceli_markdown_baglantisi_olustur,
)


def test_render_cropped_strokes_to_pil_empty():
    assert render_cropped_strokes_to_pil([]) is None
    assert render_cropped_strokes_to_pil([[]]) is None


def test_render_cropped_strokes_to_pil_tight_bbox():
    strokes = [
        [StrokePoint(100, 200, 0.5), StrokePoint(150, 230, 0.8)],
    ]
    img = render_cropped_strokes_to_pil(strokes, padding=10)
    assert img is not None
    # Expected size: (150 - 100 + 20, 230 - 200 + 20) = (70, 50)
    assert img.size == (70, 50)
    # Verify strokes were actually drawn (not solid white)
    extrema = img.convert("L").getextrema()
    assert extrema[0] < 128


def test_eskiz_dosya_adi_temizle_sanitizes_before_truncating():
    raw = 'Soru: A? B* C/D\\E|F<G>H"I ' + ("x" * 60)
    cleaned = eskiz_dosya_adi_temizle(raw, max_uzunluk=25)
    for bad in '<>:"/\\|?* ':
        assert bad not in cleaned
    assert len(cleaned) <= 25
    assert cleaned.startswith("Soru-A-B-C-D-E-F-G-H-I")


def test_eskiz_dosya_adi_temizle_reserved_names():
    assert eskiz_dosya_adi_temizle("CON", varsayilan="eskiz") == "eskiz"
    assert eskiz_dosya_adi_temizle("???", varsayilan="eskiz") == "eskiz"


def test_en_yakin_basligi_bul(tmp_path):
    note = tmp_path / "notlar.txt"
    note.write_text("# Ana Başlık\n\nMetin\n## Fizik: Optik?\nDevam\n", encoding="utf-8")
    assert en_yakin_basligi_bul(str(note), "Genel") == "Fizik: Optik?"
    assert en_yakin_basligi_bul(str(tmp_path / "yok.txt"), "Genel") == "Genel"


def test_benzersiz_png_yolu_uret_and_relative_link(tmp_path):
    p1, n1 = benzersiz_png_yolu_uret(str(tmp_path), "Fizik: Optik?", zaman_damgasi="20261227_120000")
    assert n1 == "Fizik-Optik-20261227_120000.png"
    open(p1, "wb").close()

    p2, n2 = benzersiz_png_yolu_uret(str(tmp_path), "Fizik: Optik?", zaman_damgasi="20261227_120000")
    assert n2 == "Fizik-Optik-20261227_120000-2.png"

    sub = tmp_path / "attachments"
    sub.mkdir()
    p3 = str(sub / "diagram.png")
    link = goreceli_markdown_baglantisi_olustur("Mimari [v1]", p3, str(tmp_path))
    assert link == "![Mimari  v1](attachments/diagram.png)"


def test_notebook_manager_eskiz_kaydet_todo_no_checkbox(tmp_path):
    nb = NotebookManager(app_dir=str(tmp_path))
    nb.defter_sec(2)  # Yapılacaklar
    nb.eskiz_kaydet("![Diyagram](diyagram-20261227_120000.png)")
    content = open(nb.aktif_defter_dosyasi, "r", encoding="utf-8").read()
    assert "![Diyagram](diyagram-20261227_120000.png)" in content
    assert "[ ] ![Diyagram]" not in content


def test_config_manager_persists_attachments_dir(tmp_path):
    cfg = ConfigManager(app_dir=str(tmp_path))
    att_path = str(tmp_path / "vault" / "attachments")
    cfg.attachments_dir = att_path
    cfg.kaydet()

    cfg2 = ConfigManager(app_dir=str(tmp_path))
    assert cfg2.attachments_dir == att_path
