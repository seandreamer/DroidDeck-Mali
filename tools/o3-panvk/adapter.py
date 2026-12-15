"""Retarget the repository's MIT adapter source, never its binary backend."""
from pathlib import Path
import sys
import zipfile

kit = Path(__file__).resolve().parents[2] / "DroidDeck-Mali-G615-driver-0.1.0.zip"
with zipfile.ZipFile(kit) as z:
    src = z.read("src/droiddeck_mali_icd.c").decode()
    assert src.count('"Mali-G615"') == 2
    Path(sys.argv[1]).write_text(src.replace("Mali-G615", "Mali-G2-Ultra-NX"))
