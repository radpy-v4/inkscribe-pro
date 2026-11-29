"""Compatibility entry point for InkScribe Pro's single UI implementation."""

from . import ui


# Keep the historical public name while avoiding a second, diverging UI class.
SafeArkaPlanNotDonusturucu = ui.ArkaPlanNotDonusturucu
ArkaPlanNotDonusturucu = ui.ArkaPlanNotDonusturucu
# Compatibility exports for existing callers and tests.
threading = ui.threading
messagebox = ui.messagebox


def main():
    ui.setup_logging(ui.APP_DIR)
    root = ui.tk.Tk()
    SafeArkaPlanNotDonusturucu(root)
    root.mainloop()
