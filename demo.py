import os, runpy, sys, getpass
from pathlib import Path

os.environ["UC_MODE"] = "demo"
os.environ["UC_ORIGIN"] = "http://127.0.0.1:8080"
if sys.argv[1:] == ["--razorpay-test"]:
    if not sys.stdin.isatty():
        sys.exit("Use an interactive terminal for Razorpay test credentials.")
    key = input("Razorpay test key ID (rzp_test_...): ").strip()
    if not key.startswith("rzp_test_"):
        sys.exit("Only test keys are accepted.")
    os.environ["UC_RAZORPAY_KEY_ID"] = key
    os.environ["UC_RAZORPAY_KEY_SECRET"] = getpass.getpass(
        "Test key secret (hidden): "
    ).strip()
elif sys.argv[1:]:
    sys.exit("Usage: python demo.py [--razorpay-test]")
runpy.run_path(str(Path(__file__).with_name("app.py")), run_name="__main__")
