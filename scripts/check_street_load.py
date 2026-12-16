"""Run after publishing. Set CYBRVYBE_SERIAL_IMPORT=1 for the serial reference."""
import os
from check_studio_ui import run, root

if __name__ == "__main__":
    os.environ["CYBRVYBE_RAW"] = "1"
    run("check_street_load.cpp", root / "renders/6570/growth")
