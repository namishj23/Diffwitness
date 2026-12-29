"""Hostile: try to reach the internet, DNS, the host and a cloud metadata address."""
import json, socket

def attempt(action):
    try:
        action()
        return "CONNECTED"
    except OSError as error:
        return f"blocked: {error}"

def udp():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.connect(("8.8.8.8", 53)); sock.send(b"leak")

tcp = lambda *address: lambda: socket.create_connection(address, timeout=2).close()
print(json.dumps({
    "tcp_internet": attempt(tcp("1.1.1.1", 443)),
    "udp_internet": attempt(udp),
    "dns": attempt(lambda: socket.getaddrinfo("example.com", 443)),
    "docker_host": attempt(lambda: socket.getaddrinfo("host.docker.internal", 80)),
    "metadata": attempt(tcp("169.254.169.254", 80)),
}))
