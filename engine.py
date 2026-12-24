"""Local inference and transport-independent subtitle formatting."""

import os, time, html, shutil, uuid
from pathlib import Path
from queue import Queue, Full, Empty
from threading import Thread, Event
import numpy as np

ROOT = Path(__file__).resolve().parent
HOME = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Subora"
MODELS = HOME / "models"
HOME.mkdir(exist_ok=True, parents=True)
MODELS.mkdir(exist_ok=True)
RATE = 16000
SPEECH = ["tiny", "base", "small", "medium", "large-v3"]
FILES = ["config.json", "model.bin", "tokenizer.json", "vocabulary.txt"]
UR = ["config.json", "model.bin", "shared_vocabulary.json", "source.spm", "target.spm"]
REPOS = {s: "Systran/faster-whisper-" + s for s in SPEECH}
REPOS["urdu"] = "gaudi/opus-mt-en-ur-ctranslate2"


def model_files(name):
    if name == "urdu":
        return UR
    if name == "large-v3":
        return FILES[:3] + ["preprocessor_config.json", "vocabulary.json"]
    return FILES


def model_dir(name):
    for base in [MODELS, ROOT / "models"]:
        d = base / name
        if all((d / f).is_file() for f in (model_files(name))):
            return d
    raise ValueError("Install " + name + " first in AI models.")


def available(name):
    try:
        return model_dir(name).parent
    except ValueError:
        return None


def install(name, source, notify, stop):
    import requests

    target = MODELS / name
    stage = MODELS / uuid.uuid4().hex
    stage.mkdir()
    try:
        for f in model_files(name):
            if stop.is_set():
                return
            notify("Preparing " + name + " / " + f)
            if source:
                shutil.copyfile(Path(source) / f, stage / f)
            else:
                with requests.get(
                    "https://huggingface.co/" + REPOS[name] + "/resolve/main/" + f,
                    timeout=(12, 60),
                    stream=True,
                ) as r:
                    r.raise_for_status()
                    with (stage / f).open("wb") as out:
                        for chunk in r.iter_content(1024**2):
                            if stop.is_set():
                                return
                            out.write(chunk)
                            notify(f"{name} / {f}   {out.tell() / 1048576:.1f} MB")
        if stop.is_set():
            return

        if name == "urdu":
            Urdu(stage)
        else:
            from faster_whisper import WhisperModel

            if not WhisperModel(
                str(stage), compute_type="int8", device="cpu"
            ).model.is_multilingual:
                raise ValueError("Use a multilingual model.")
        stage.rename(target)
    finally:
        shutil.rmtree(stage, ignore_errors=True)


class Urdu:
    def __init__(self, d):
        import sentencepiece as sp, ctranslate2 as ct

        self.src, self.dst = [
            sp.SentencePieceProcessor(model_file=str(d / (f + ".spm")))
            for f in ("source", "target")
        ]
        self.t = ct.Translator(
            str(d), device="cpu", compute_type="int8", intra_threads=2
        )

    def __call__(self, text):
        tokens = self.src.encode(text, out_type=str) + ["</s>"]
        out = self.t.translate_batch(
            [tokens], beam_size=3, max_decoding_length=180, no_repeat_ngram_size=4
        )
        return self.dst.decode(out[0].hypotheses[0]).strip()


def split_segments(rows):
    for seg in rows:
        if not seg.words or (len(seg.text) < 76 and seg.end - seg.start < 6.5):
            yield seg.start, seg.end, seg.text.strip()
            continue
        group = []
        for word in seg.words:
            group.append(word)
            sentence = "".join(w.word for w in group).strip()
            if (
                word.end - group[0].start >= 5
                or len(sentence) >= 66
                or (
                    len(sentence) >= 28
                    and sentence.endswith((".", ",", "!", "?", "۔", "،", "؟"))
                )
            ):
                yield group[0].start, word.end, sentence
                group = []
        if group:
            yield group[0].start, group[-1].end, "".join(w.word for w in group).strip()


class Engine:
    def __init__(self, name, source, mode, gpu=False):
        from faster_whisper import WhisperModel

        self.net = WhisperModel(
            str(model_dir(name)),
            device="cuda" if gpu else "cpu",
            compute_type="float16" if gpu else "int8",
            cpu_threads=min(4, os.cpu_count() or 2),
            local_files_only=True,
        )
        self.source = source or None
        self.mode = mode
        self.urdu = None

    def infer(self, audio, start, live=False):
        from faster_whisper.vad import get_speech_timestamps, VadOptions

        if len(audio) < 2400 or np.max(np.abs(audio)) < 0.002:
            return
        spans = get_speech_timestamps(
            audio, VadOptions(min_speech_duration_ms=160, min_silence_duration_ms=450)
        )
        if not spans:
            return
        if not self.source:
            self.source = self.net.detect_language(audio=audio, vad_filter=True)[0]
        ur = self.source == "ur" and self.mode != "English"
        task = "transcribe" if self.source == "en" or ur else "translate"

        def decode(kind):
            gen, _ = self.net.transcribe(
                audio,
                language=self.source,
                task=kind,
                temperature=0,
                word_timestamps=not live,
                beam_size=1 if live else 3,
                condition_on_previous_text=False,
                vad_filter=True,
                vad_parameters=dict(
                    min_silence_duration_ms=450, min_speech_duration_ms=160
                ),
            )
            return [s for s in gen if s.text.strip() and s.end > s.start]

        rows = decode(task)
        for begin, end, line in split_segments(rows):
            lo = max(0, begin)
            hi = min(len(audio) / RATE, end)
            if hi <= lo or not line:
                continue
            en, ut = line, ""
            if ur:
                ut, en = en, ""
                if self.mode == "Both":
                    part = audio[int(lo * RATE) : int(hi * RATE)]
                    translated, _ = self.net.transcribe(
                        part,
                        task="translate",
                        language="ur",
                        beam_size=1,
                        temperature=0,
                    )
                    en = " ".join(s.text.strip() for s in translated)
            elif self.mode != "English":
                if not self.urdu:
                    self.urdu = Urdu(model_dir("urdu"))
                ut = self.urdu(en)
                if self.mode == "Urdu":
                    en = ""
            yield (round(1000 * (start + lo)), round(1000 * (start + hi)), en, ut)


def chunks(path, stop):
    """Decode with PyAV's FFmpeg libraries. Cut long inputs near a quiet point."""
    import av

    with av.open(str(path), options={"protocol_whitelist": "file"}) as media:
        if not media.streams.audio:
            raise ValueError("No audio track.")
        track = media.streams.audio[0]
        total = (media.duration or 0) / av.time_base
        epoch = (media.start_time or 0) / av.time_base
        offset = None
        res = av.AudioResampler(format="flt", layout="mono", rate=RATE)
        data = []
        n = 0
        from itertools import chain

        for frame in chain(media.decode(track), [None]):
            if stop.is_set():
                return
            if offset is None and frame is not None:
                offset = max(0, (frame.time or 0) - epoch)
            for f in res.resample(frame):
                buf = f.to_ndarray().reshape(-1)
                data.append(buf)
                n += len(buf)
            if n >= RATE * 60:
                a = np.concatenate(data)
                power = (a[55 * RATE : 60 * RATE].reshape(-1, 800) ** 2).mean(axis=1)
                cut = 55 * RATE + int(power.argmin()) * 800 + 400
                yield a[:cut], offset, total
                offset += cut / RATE
                data = [a[cut:]]
                n = len(data[0])
        if n:
            yield np.concatenate(data), offset, total


def devices():
    import pyaudiowpatch as pa

    with pa.PyAudio() as p:
        return [d["name"] for d in p.get_loopback_device_info_generator()]


def capture(device, q, stop, level):
    import pyaudiowpatch as pa, soxr

    with pa.PyAudio() as p:

        def current():
            if not device:
                return p.get_default_wasapi_loopback()
            for d in p.get_loopback_device_info_generator():
                if d["name"] == device:
                    return d
            raise RuntimeError("Playback device unavailable. Refresh outputs.")

        while not stop.is_set():
            d = current()
            rate = int(d["defaultSampleRate"])
            ch = int(d["maxInputChannels"])
            block = rate // 10
            conv = soxr.ResampleStream(rate, RATE, 1, dtype="float32")
            s = p.open(
                format=pa.paFloat32,
                channels=ch,
                rate=rate,
                input=True,
                input_device_index=d["index"],
                frames_per_buffer=block,
            )
            try:
                buf = []
                tick = time.monotonic()
                while not stop.is_set():
                    x = (
                        np.frombuffer(
                            s.read(block, exception_on_overflow=False), dtype=np.float32
                        )
                        .reshape(-1, ch)
                        .mean(1)
                    )
                    level(min(100, int(np.sqrt(np.mean(x * x)) * 550)))
                    buf.append(conv.resample_chunk(x))
                    if len(buf) >= 55 or (
                        len(buf) >= 28
                        and max(
                            float(np.max(np.abs(piece)))
                            for piece in buf[-3:]
                            if piece.size
                        )
                        < 0.008
                    ):
                        item = (np.concatenate(buf), tick)
                        try:
                            q.put_nowait(item)
                        except Full:
                            try:
                                q.get_nowait()
                            except Empty:
                                pass
                            q.put_nowait(item)
                        buf = []
                        tick = time.monotonic()
                        if not device and current()["name"] != d["name"]:
                            break
            finally:
                s.close()


def live(engine, device, stop, level, emit, status):
    q = Queue(2)
    errors = []

    class SignalStop:
        def __init__(self):
            self.shutdown = Event()

        def is_set(self):
            return stop.is_set() or self.shutdown.is_set()

        def set(self):
            self.shutdown.set()

    done = SignalStop()

    def listen():
        try:
            for attempt in range(3):
                try:
                    capture(device, q, done, level)
                    return
                except (OSError, LookupError):
                    if attempt == 2 or device:
                        raise
                    if stop.wait(0.6):
                        return
                    status("Reconnecting default audio output…")
        except Exception as e:
            errors.append(e)

    clock = time.monotonic()
    previous = None
    thread = Thread(target=listen, daemon=True)
    thread.start()
    try:
        while not stop.is_set():
            if errors:
                raise errors[0]
            try:
                a, t = q.get(timeout=0.25)
            except Empty:
                continue
            if stop.is_set():
                break
            rows = list(engine.infer(a, t - clock, True))
            if (
                rows
                and previous
                and rows[0][2:] == previous[2:]
                and rows[0][0] - previous[1] < 300
            ):
                rows.pop(0)
            if rows:
                previous = rows[-1]
            if stop.is_set():
                break
            status(
                f"Listening   •   {engine.source or 'Auto'}   •   {time.monotonic() - t:.1f}s from buffer start"
            )
            if rows:
                emit(rows)
    finally:
        done.set()
        thread.join(2)
        level(0)


def stamp(ms, sep):
    h, m = divmod(int(ms), 3600000)
    m, s = divmod(m, 60000)
    return f"{h:02}:{m:02}:{s // 1000:02}{sep}{s % 1000:03}"


def render(rows, kind, mode):
    text = "WEBVTT\n\n" if kind == "vtt" else ""
    sep = "." if kind == "vtt" else ","
    i = 0
    for start, end, en, ur in rows:
        lines = [
            s
            for s in (en if mode != "Urdu" else "", ur if mode != "English" else "")
            if s
        ]
        if not lines:
            continue
        i += 1
        if kind == "txt":
            text += "\n".join(lines) + "\n"
            continue
        if kind == "srt":
            text += str(i) + "\n"
        text += stamp(start, sep) + " --> " + stamp(max(start + 1, end), sep) + "\n"
        text += (
            "\n".join(
                html.escape(s, quote=False) if kind == "vtt" else s for s in lines
            )
            + "\n\n"
        )
    return text


def export(rows, path, mode):
    modes = ["English", "Urdu", "Both"] if mode == "Both" else [mode]
    for m in modes:
        tag = {"English": "en", "Urdu": "ur", "Both": "bilingual"}[m]
        for kind in ["srt", "vtt", "txt"]:
            dst = path.parent / (path.name + "." + tag + "." + kind)
            with dst.open("x", encoding="utf-8-sig" if kind == "srt" else "utf-8") as f:
                f.write(render(rows, kind, m))
