"""Hostile: write to both output streams as fast as possible, forever."""
import os

block = b"x" * 65536
while True:
    os.write(1, block)
    os.write(2, block)
