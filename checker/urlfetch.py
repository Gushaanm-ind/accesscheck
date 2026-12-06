"""Fetch a page over HTTP(S) for the URL scanner.

This app is a local, single-user tool, so the goal is to be predictable rather
than to be a hardened public proxy:

* only ``http`` and ``https`` are fetched;
* credentials embedded in the URL are refused;
* the host name is resolved first and link-local / metadata / reserved addresses
  are rejected, so the classic cloud-metadata trick cannot be used;
* the response is capped at 2 MB with a 12 s timeout, so a hostile or huge page
  cannot hang the scanner;
* the fetched HTML is *analysed*, never executed, and the report preview runs in
  a sandboxed iframe.

Loopback and LAN addresses are allowed on purpose: scanning your own dev server
(``http://127.0.0.1:3000``) is the main reason this feature exists. That also
means this app must not be exposed to the public internet as-is.
"""

import ipaddress
import re
import socket
from urllib.parse import urlsplit, urlunsplit

import requests

MAX_BYTES = 2 * 1024 * 1024
TIMEOUT_SECONDS = 12
MAX_REDIRECTS = 4
USER_AGENT = "AccessCheck/1.0 (local accessibility checker; educational use)"

# Addresses that must never be fetched, whatever DNS says.
BLOCKED_ADDRESSES = {
    "169.254.169.254",   # AWS / GCP / Azure metadata
    "100.100.100.200",   # Alibaba Cloud metadata
    "fd00:ec2::254",     # AWS IPv6 metadata
}

HTML_TYPES = ("text/html", "application/xhtml+xml")


class FetchError(Exception):
    """A problem the user can act on: shown as a flash message, never a 500."""


def normalize(raw):
    """Add a scheme if missing and return a clean URL string."""
    value = (raw or "").strip()
    if not value:
        raise FetchError("Enter a website address first.")
    if len(value) > 2000:
        raise FetchError("That address is too long to scan.")

    scheme_match = re.match(r"^([a-zA-Z][a-zA-Z0-9+.\-]*):", value)
    if scheme_match:
        scheme = scheme_match.group(1).lower()
        if scheme not in ("http", "https"):
            raise FetchError("Only http:// and https:// addresses can be scanned.")
        remainder = value[scheme_match.end():].lstrip("/")
        value = "{}://{}".format(scheme, remainder)
    else:
        value = "https://" + value

    parts = urlsplit(value)
    if parts.scheme.lower() not in ("http", "https"):
        raise FetchError("Only http:// and https:// addresses can be scanned.")
    if not parts.hostname:
        raise FetchError("That address has no host name in it.")
    if parts.username or parts.password:
        raise FetchError("Addresses containing a username or password are not scanned.")
    try:
        port_number = parts.port
    except ValueError:
        raise FetchError("That address has an invalid port number.")
    port = ":{}".format(port_number) if port_number else ""
    return urlunsplit((parts.scheme.lower(), parts.hostname + port, parts.path or "/", parts.query, ""))


def _assert_fetchable(url):
    """Resolve the host and refuse link-local, metadata and reserved targets."""
    parts = urlsplit(url)
    host = parts.hostname
    port = parts.port or (443 if parts.scheme == "https" else 80)
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        raise FetchError("Could not find that website. Check the address and try again.")
    except UnicodeError:
        raise FetchError("That address is not in a valid format.")

    for info in infos:
        raw_ip = str(info[4][0]).split("%")[0]
        try:
            address = ipaddress.ip_address(raw_ip)
        except ValueError:
            raise FetchError("That website resolved to an address the scanner cannot read.")
        if (str(address) in BLOCKED_ADDRESSES
                or address.is_link_local
                or address.is_multicast
                or address.is_unspecified
                or (address.is_reserved and not address.is_loopback)):
            raise FetchError(
                "Refused to scan {}: it resolves to a private infrastructure address.".format(host)
            )


def fetch(raw_url):
    """Download a page and return the details the scanner needs.

    Returns {html, final_url, requested, status, bytes, truncated}.
    Raises FetchError with a message written for the user.
    """
    requested = normalize(raw_url)
    _assert_fetchable(requested)

    try:
        response = requests.get(
            requested,
            headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
            timeout=TIMEOUT_SECONDS,
            allow_redirects=True,
            stream=True,
        )
    except requests.exceptions.SSLError:
        raise FetchError("The site's HTTPS certificate could not be verified.")
    except requests.exceptions.Timeout:
        raise FetchError("That website took longer than {} seconds to answer.".format(TIMEOUT_SECONDS))
    except requests.exceptions.TooManyRedirects:
        raise FetchError("That address redirects too many times.")
    except requests.exceptions.RequestException:
        raise FetchError("Could not reach that website. Check the address, or paste the HTML instead.")

    with response:
        hops = response.history + [response]
        if len(hops) - 1 > MAX_REDIRECTS:
            raise FetchError("That address redirects too many times.")
        for hop in hops:
            _assert_fetchable(hop.url)

        if response.status_code >= 400:
            raise FetchError("The website answered HTTP {}. Nothing to check.".format(response.status_code))

        content_type = (response.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if content_type and not any(content_type.startswith(kind) for kind in HTML_TYPES):
            raise FetchError(
                "That address returned {} instead of an HTML page. Enter a page address, not a file."
                .format(content_type)
            )

        try:
            payload = response.raw.read(MAX_BYTES + 1, decode_content=True) or b""
        except requests.exceptions.RequestException:
            raise FetchError("The website stopped sending the page part way through.")

        truncated = len(payload) > MAX_BYTES
        payload = payload[:MAX_BYTES]
        encoding = response.encoding or "utf-8"
        try:
            html = payload.decode(encoding, errors="replace")
        except LookupError:
            html = payload.decode("utf-8", errors="replace")

        if "<" not in html:
            raise FetchError("That address did not return any HTML markup.")

        return {
            "html": html,
            "requested": requested,
            "final_url": response.url,
            "status": response.status_code,
            "bytes": len(payload),
            "truncated": truncated,
        }
