import os, runpy
from pathlib import Path

os.environ["UC_MODE"] = "demo"
os.environ["UC_ORIGIN"] = "http://127.0.0.1:8080"
runpy.run_path(str(Path(__file__).with_name("app.py")), run_name="__main__")
