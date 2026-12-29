"""Hostile: close all output, as if finished, but keep running."""
import os, time

os.close(1)
os.close(2)
time.sleep(600)
