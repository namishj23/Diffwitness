"""Hostile: ignore polite signals, start detached children, then spin forever."""
import os, signal

for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
    signal.signal(number, signal.SIG_IGN)
for _ in range(3):
    if os.fork() == 0:
        os.setsid()
        break
print("looping", flush=True)
while True:
    pass
