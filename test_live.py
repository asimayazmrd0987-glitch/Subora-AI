"""Replay user-supplied media through the live queue without touching audio devices."""

import time, sys
from unittest.mock import patch
import engine as e


def check(path):
    stop = e.Event()
    a, _, _ = next(e.chunks(path, stop))

    def replay(device, q, done, level):
        q.put((a[: e.RATE * 4], time.monotonic()))
        while not done.is_set():
            time.sleep(0.02)

    model = e.Engine("tiny", "en", "Both")
    result = []

    def receive(rows):
        result.extend(rows)
        stop.set()

    from threading import Timer

    timer = Timer(30, stop.set)
    timer.start()
    try:
        with patch.object(e, "capture", replay):
            e.live(model, "", stop, lambda x: None, receive, print)
        assert result and result[0][2] and result[0][3], result
        print(result)
    finally:
        timer.cancel()


if __name__ == "__main__":
    check(sys.argv[1])
