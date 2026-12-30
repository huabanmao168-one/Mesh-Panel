"""Single-process sliding window for failed and pending logins."""
from collections import OrderedDict
from ipaddress import ip_address, ip_network
from math import ceil
from threading import Lock
from time import monotonic


# https://www.cloudflare.com/ips-v4 and /ips-v6
CF_NETWORKS = tuple(map(ip_network, """
173.245.48.0/20 103.21.244.0/22 103.22.200.0/22 103.31.4.0/22
141.101.64.0/18 108.162.192.0/18 190.93.240.0/20 188.114.96.0/20
197.234.240.0/22 198.41.128.0/17 162.158.0.0/15 104.16.0.0/13
104.24.0.0/14 172.64.0.0/13 131.0.72.0/22
2400:cb00::/32 2606:4700::/32 2803:f800::/32 2405:b500::/32
2405:8100::/32 2a06:98c0::/29 2c0f:f248::/32
""".split()))


def login_host(peer, headers, trust_cf):
    try:
        addr = ip_address(peer)
    except ValueError:
        return "unknown"
    addr = getattr(addr, "ipv4_mapped", None) or addr
    if trust_cf and len(headers) == 1 and any(addr in net for net in CF_NETWORKS):
        value = headers[0].strip()
        if "%" not in value:
            try:
                addr = ip_address(value)
            except ValueError:
                pass
    return str(getattr(addr, "ipv4_mapped", None) or addr)


class LoginLimit:
    WINDOW = 300
    LIMIT = 5
    MAX_CLIENTS = 8192

    def __init__(self):
        self._clients = OrderedDict()
        self._lock = Lock()

    def reserve(self, host):
        with self._lock:
            now = monotonic()
            cutoff = now - self.WINDOW
            while self._clients:
                oldest = next(iter(self._clients.values()))
                if max(oldest.values()) > cutoff:
                    break
                self._clients.popitem(last=False)
            if host not in self._clients and len(self._clients) >= self.MAX_CLIENTS:
                return None, 30
            attempts = self._clients.setdefault(host, {})
            for key, timestamp in list(attempts.items()):
                if timestamp <= cutoff:
                    del attempts[key]
            if len(attempts) >= self.LIMIT:
                return None, ceil(min(attempts.values()) - cutoff)
            ticket = object()
            attempts[ticket] = now
            self._clients.move_to_end(host)
            return ticket, 0

    def release(self, host, ticket):
        with self._lock:
            attempts = self._clients.get(host)
            if attempts:
                attempts.pop(ticket, None)
                if not attempts:
                    del self._clients[host]
