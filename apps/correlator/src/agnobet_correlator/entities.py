"""Entity resolution: how much an IP address tells us about *which machine* acted.

An IP address is not a host. Three identity strengths:

* ``strong``  — inside a configured internal network and not a known shared
  address. Within one observation domain (same capture) it is treated as one
  machine. Remaining risk (DHCP churn inside a long capture) is documented.
* ``weak``    — outside the internal networks (public/unknown). Many machines
  may hide behind it; host identity alone never satisfies a rule.
* ``refused`` — a configured shared address (NAT gateway, proxy, VPN
  concentrator, jump host). Never accepted as a correlation anchor.
"""

from __future__ import annotations

import ipaddress
from functools import lru_cache
from typing import Literal

from agnobet_correlator.config import EntityConfig

Identity = Literal["strong", "weak", "refused"]


class EntityResolver:
    def __init__(self, cfg: EntityConfig) -> None:
        self._internal = tuple(ipaddress.ip_network(n) for n in cfg.internal_networks)
        self._shared = tuple(ipaddress.ip_network(n) for n in cfg.shared_addresses)
        self.identity = lru_cache(maxsize=65_536)(self._identity)

    def _identity(self, ip: str) -> Identity:
        try:
            addr = ipaddress.ip_address(ip)
        except ValueError:
            return "refused"
        if any(addr.version == n.version and addr in n for n in self._shared):
            return "refused"
        if any(addr.version == n.version and addr in n for n in self._internal):
            return "strong"
        return "weak"

    def internal(self, ip: str | None) -> bool:
        return ip is not None and self.identity(ip) == "strong"
