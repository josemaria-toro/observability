"""Unit tests of the resolution of the origin IP (requirements: origin IP)."""

import pytest

from observability.adapters.inbound.grpc.origin_ip_resolver import OriginIpResolver

PEER = "ipv4:198.51.100.20:54321"
HEADER = "x-forwarded-for"


def without_proxy() -> OriginIpResolver:
    return OriginIpResolver(behind_proxy=False, header=HEADER, trusted_proxies=None)


def behind_proxy(trusted_proxies: int) -> OriginIpResolver:
    return OriginIpResolver(behind_proxy=True, header=HEADER, trusted_proxies=trusted_proxies)


def test_request_that_claims_another_ip() -> None:
    resolver = without_proxy()

    assert resolver.resolve(PEER, {HEADER: "203.0.113.7"}) == "198.51.100.20"


def test_request_through_one_trusted_proxy() -> None:
    assert behind_proxy(1).resolve(PEER, {HEADER: "203.0.113.7"}) == "203.0.113.7"


def test_request_through_two_trusted_proxies() -> None:
    resolver = behind_proxy(2)

    assert resolver.resolve(PEER, {HEADER: "203.0.113.7, 10.0.0.2"}) == "203.0.113.7"


def test_header_with_fewer_entries_than_trusted_proxies() -> None:
    resolver = behind_proxy(2)

    assert resolver.resolve("ipv4:10.0.0.2:443", {HEADER: "203.0.113.7"}) == "10.0.0.2"


def test_missing_header_behind_a_proxy() -> None:
    assert behind_proxy(1).resolve("ipv4:10.0.0.2:443", {}) == "10.0.0.2"


def test_a_header_without_a_valid_address_is_ignored() -> None:
    assert behind_proxy(1).resolve("ipv4:10.0.0.2:443", {HEADER: "not-an-ip"}) == "10.0.0.2"


def test_a_spoofed_entry_added_by_the_client_is_not_trusted() -> None:
    # The client sent "6.6.6.6"; the trusted proxy appended the address it saw, "203.0.113.7".
    resolver = behind_proxy(1)

    assert resolver.resolve(PEER, {HEADER: "6.6.6.6, 203.0.113.7"}) == "203.0.113.7"


def test_the_header_name_is_not_case_sensitive() -> None:
    resolver = OriginIpResolver(behind_proxy=True, header="X-Forwarded-For", trusted_proxies=1)

    assert resolver.resolve(PEER, {"x-forwarded-for": "203.0.113.7"}) == "203.0.113.7"


@pytest.mark.parametrize(
    ("peer", "expected"),
    [
        ("ipv4:198.51.100.20:54321", "198.51.100.20"),
        ("ipv6:[2001:db8::1]:54321", "2001:db8::1"),
        ("ipv6:%5B2001:db8::1%5D:54321", "2001:db8::1"),
        ("unix:/tmp/ingestion.sock", None),
        ("ipv4:not-an-ip:54321", None),
    ],
)
def test_the_address_of_the_connection(peer: str, expected: str | None) -> None:
    assert without_proxy().resolve(peer, {}) == expected
