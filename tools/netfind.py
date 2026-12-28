"""Find a device on the local network by its WiFi MAC: ARP table first, else ping every /24 this
PC is on and read the ARP table again. mDNS doesn't get through the office WiFi, unicast does.
Used by tools/button_ota.py and the dashboard."""
import concurrent.futures as cf
import ipaddress
import platform
import socket
import subprocess


def local_nets():
    ips = {a[4][0] for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)}
    return sorted({ipaddress.ip_network(f"{ip}/24", strict=False) for ip in ips if not ip.startswith(("127.", "169.254."))},
                  key=str)


def arp_lookup(mac: str):
    want = mac.lower().replace(":", "-")
    out = subprocess.run(["arp", "-a"], capture_output=True, text=True).stdout.lower().replace(":", "-")
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1] == want:
            return parts[0]
    return None


def find_by_mac(mac: str):
    """The device's IPv4 address, or None."""
    ip = arp_lookup(mac)
    if ip:
        return ip
    win = platform.system() == "Windows"
    nets = local_nets()
    print("looking for", mac, "on", ", ".join(map(str, nets)), "...")

    def ping(host):
        cmd = ["ping", "-n", "1", "-w", "400", host] if win else ["ping", "-c", "1", "-W", "1", host]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    with cf.ThreadPoolExecutor(128) as pool:
        list(pool.map(ping, [str(h) for n in nets for h in n.hosts()]))
    ip = arp_lookup(mac)
    return ip
