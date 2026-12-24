import engine as e

for n in ("tiny", "urdu"):
    if not e.available(n):
        e.install(n, "", print, e.Event())
