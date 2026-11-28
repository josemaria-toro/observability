"""Resolves the IP address a request came from."""

import ipaddress
import re
from collections.abc import Mapping
from urllib.parse import unquote

_PEER = re.compile(r"ipv4:(?P<v4>[^:]+):\d+|ipv6:\[(?P<v6>[^\]]+)\]:\d+")


def _valid_address(value: str) -> str | None:
    """Return the normalized address, or None when the value is not an IP address."""
    try:
        return str(ipaddress.ip_address(value.strip()))
    except ValueError:
        return None


class OriginIpResolver:
    """Takes the origin IP from the connection, or from a header when a proxy is trusted."""

    def __init__(self, behind_proxy: bool, header: str, trusted_proxies: int | None) -> None:
        """Create the resolver.

        Args:
            behind_proxy: Whether the platform runs behind a proxy. Without it, no header counts.
            header: Name of the header that carries the addresses, such as `x-forwarded-for`.
            trusted_proxies: Position, counted from the right of the header, of the client address.
        """
        self._behind_proxy = behind_proxy
        self._header = header.lower()
        self._trusted_proxies = trusted_proxies

    def resolve(self, peer: str, metadata: Mapping[str, str]) -> str | None:
        """Resolve the origin IP of a request.

        Behind a proxy it is the entry of the header at the position of the trusted proxies,
        counted from the right. If the header is missing, has fewer entries or holds no valid
        address, and always without a proxy, it is the address of the connection.

        Args:
            peer: The peer of the call, as gRPC describes it (`ipv4:198.51.100.20:54321`).
            metadata: The request headers, with lowercase names.

        Returns:
            The IP address, or None when it cannot be known (for example a local socket).
        """
        if self._behind_proxy and self._trusted_proxies:
            from_header = self._from_header(metadata.get(self._header), self._trusted_proxies)
            if from_header is not None:
                return from_header
        return self._from_peer(peer)

    @staticmethod
    def _from_header(value: str | None, trusted_proxies: int) -> str | None:
        if not value:
            return None
        entries = value.split(",")
        if len(entries) < trusted_proxies:
            return None
        return _valid_address(entries[-trusted_proxies])

    @staticmethod
    def _from_peer(peer: str) -> str | None:
        match = _PEER.fullmatch(unquote(peer))
        if match is None:
            return None
        return _valid_address(match["v4"] or match["v6"])
