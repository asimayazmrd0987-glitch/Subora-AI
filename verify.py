"""Exercise the actual models, without a download or microphone."""

import sys, os

os.environ["HF_HUB_OFFLINE"] = "1"
import engine as e


def verify():
    for n in ["tiny", "urdu"]:
        print("Found", e.model_dir(n))
    print("Urdu translation:", e.Urdu(e.model_dir("urdu"))("Where are we going?"))
    model = e.Engine("tiny", "", "Both")
    assert not list(model.infer(e.np.zeros(16000, dtype="float32"), 0))
    print("Whisper loaded. Silence check passed.")
    if sys.platform == "win32":
        print("Audio outputs:", e.devices())
    if len(sys.argv) > 1:
        for a, t, _ in e.chunks(sys.argv[1], e.Event()):
            print(e.render(list(model.infer(a, t)), "srt", "Both"))
            break


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    verify()
