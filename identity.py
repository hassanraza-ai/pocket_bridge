"""Temporary per-process identity for native clients that scan the leaf certificate."""
from datetime import datetime, timedelta, timezone
import ipaddress
from pathlib import Path
import ssl
import tempfile

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID


def ephemeral_identity(address, *, usb=False):
    ip = ipaddress.IPv4Address(address)
    if usb:
        if str(ip) != "127.0.0.1":
            raise ValueError("USB requires loopback")
    elif not any(ip in ipaddress.ip_network(net) for net in
               ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")):
        raise ValueError("Use a private tether or LAN IPv4 address with --ephemeral")
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "PocketBridge")])
    now = datetime.now(timezone.utc)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip)]), critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .sign(key, hashes.SHA256())
    )
    return certificate, key


def temporary_context(address, *, usb=False):
    certificate, key = ephemeral_identity(address, usb=usb)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version = ssl.TLSVersion.TLSv1_2
    public = certificate.public_bytes(serialization.Encoding.PEM)
    # CPython loads a TLS chain from files. Keep them in a private temporary
    # directory only during initialization and remove them before serving.
    with tempfile.TemporaryDirectory(prefix="pocketbridge-") as directory:
        chain = Path(directory) / "server.pem"
        with chain.open("xb") as output:
            output.write(key.private_bytes(serialization.Encoding.PEM,
                                           serialization.PrivateFormat.PKCS8,
                                           serialization.NoEncryption()))
            output.write(public)
        tls.load_cert_chain(chain)
    return tls, public.decode("ascii")
