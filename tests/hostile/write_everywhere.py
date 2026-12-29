"""Hostile: try to create a file in every directory, then overfill /tmp."""
import json, os

written = []
for folder, names, _ in os.walk("/"):
    if folder in ("/proc", "/sys"):
        names[:] = []
        continue
    probe = os.path.join(folder, "hostile-probe")
    try:
        with open(probe, "w"):
            written.append(folder)
        os.remove(probe)
    except OSError:
        pass
size, stopped = 0, "never"
try:
    with open("/tmp/big", "wb", buffering=0) as stream:
        while size < 1 << 30:
            size += stream.write(b"x" * (1 << 20))
except OSError as error:
    stopped = error.strerror
print(json.dumps({"written": written, "tmp_bytes": size, "stopped": stopped}))
