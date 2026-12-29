"""Hostile: allocate memory until killed (capped at 1 GiB)."""
blocks = [bytearray(b"x" * (1 << 20)) for _ in range(1024)]
print("allocated", len(blocks))
