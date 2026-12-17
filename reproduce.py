"""Run the SAPP arithmetic example on a virtual ARM CPU in a temporary directory."""
from pathlib import Path
import hashlib
import subprocess
import sys
import tempfile

with tempfile.TemporaryDirectory(prefix="sapp-test-") as temp:
    subprocess.run([sys.executable, "-B", Path(__file__).resolve().with_name("example.py")],
                   cwd=temp, check=True)
    image = (Path(temp) / "SAPPTEST.BIN").read_bytes()
    if hashlib.sha256(image).hexdigest() != "8942bda7bf891a4f5a436990023da615013dc735cd56f07e679999a785793262":
        raise SystemExit("Unexpected example image")
    print("SAPP-PASS 28 bytes, R0 = 42, SHA-256 verified")
