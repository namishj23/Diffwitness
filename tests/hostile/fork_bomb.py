"""Hostile: start processes until refused (capped, so a broken limit cannot hurt the host)."""
import os, time

count = 0
try:
    while count < 400:
        if os.fork() == 0:
            time.sleep(30)
            os._exit(0)
        count += 1
except OSError:
    pass
print(count, flush=True)
os._exit(0)
