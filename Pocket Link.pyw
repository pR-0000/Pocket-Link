"""Pocket Link for the Rev. B adapter."""

import sys
import traceback
from pathlib import Path

from pocket.config import config_path, load_settings
from sharp_link.bootstrap import ensure_runtime, show_startup_error

if __name__ == "__main__":
    try:
        if ensure_runtime(Path(__file__).resolve(), load_settings(config_path())["language"]):
            from pocket.gui import App

            App().mainloop()
    except Exception:
        show_startup_error(traceback.format_exc())
        sys.exit(1)
