import os, tempfile, unittest, time
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["HF_HUB_OFFLINE"] = "1"
tmp = tempfile.TemporaryDirectory()
os.environ["LOCALAPPDATA"] = tmp.name
import main
import engine as e


class Checks(unittest.TestCase):
    def test_formats(self):
        r = [(3600001, 3602000, "Tom & Ann", "ہم")]
        self.assertIn("01:00:00,001", e.render(r, "srt", "Both"))
        self.assertIn("Tom &amp; Ann", e.render(r, "vtt", "English"))
        self.assertEqual(e.render(r, "txt", "Urdu"), "ہم\n")
        self.assertEqual(e.render(r, "txt", "English"), "Tom & Ann\n")

    def test_export(self):
        folder = Path(tmp.name) / "out"
        folder.mkdir()
        e.export([(0, 500, "Hello", "سلام")], folder / "one", "Both")
        self.assertEqual(len(list(folder.iterdir())), 9)
        with self.assertRaises(FileExistsError):
            e.export([(0, 500, "Hello", "سلام")], folder / "one", "Both")

    def test_gui(self):
        a = main.app()
        w = main.Window()
        w.show()
        a.processEvents()
        for i in range(7):
            w.nav.setCurrentRow(i)
            a.processEvents()
            self.assertTrue(w.pages.currentWidget().isVisible())
        w.sample()
        a.processEvents()
        self.assertTrue(w.overlay.isVisible())
        w.toggle()
        self.assertFalse(w.overlay.isVisible())
        w.run("Live", lambda stop: stop.wait(1))
        self.assertEqual(w.livebtn.text(), "Live session active")
        self.assertFalse(w.livebtn.isEnabled())
        w.stop()
        w.worker.join(2)
        self.assertFalse(w.worker.is_alive())
        a.processEvents()
        self.assertEqual(w.livebtn.text(), "Start listening")
        self.assertTrue(w.livebtn.isEnabled())
        if "TEST_MEDIA" in os.environ:
            errors = []
            w.bus.error.disconnect()
            w.bus.error.connect(errors.append)
            w.nav.setCurrentRow(2)
            w.queue.addItems([os.environ["TEST_MEDIA"]] * 2)
            w.mode.setCurrentText("Both")
            w.output.setText(tmp.name)
            w.generate()
            until = time.time() + 180
            while w.task and time.time() < until:
                a.processEvents()
                time.sleep(0.03)
            self.assertFalse(errors, errors)
            self.assertEqual(w.library.count(), 2)
            self.assertEqual(len(list(Path(tmp.name).glob("*_*/*.srt"))), 6)
            w.library.setCurrentRow(0)
            a.processEvents()
            self.assertTrue(w.preview.toPlainText())
        w.nav.setCurrentRow(0)
        a.processEvents()
        if "SHOT" in os.environ:
            w.grab().save(os.environ["SHOT"])
        w.close()


if __name__ == "__main__":
    unittest.main()
