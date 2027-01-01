import ipaddress
import ssl
import unittest

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization

from bridge import pairing_url
from diagnostics import verify_identity
from identity import ephemeral_identity, temporary_context


class NativeIdentity(unittest.TestCase):
    address = "192.168.42.10"

    def test_leaf(self):
        cert, _ = ephemeral_identity(self.address)
        pem = cert.public_bytes(serialization.Encoding.PEM).decode()
        url = pairing_url("https://" + self.address + ":8443", pem)
        self.assertEqual(url.split("#pb1=")[1], cert.fingerprint(hashes.SHA256()).hex())
        names = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        self.assertEqual(names.get_values_for_type(x509.IPAddress), [ipaddress.ip_address(self.address)])
        self.assertFalse(cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca)

    def test_not_reused(self):
        first, _ = ephemeral_identity(self.address)
        other, _ = ephemeral_identity(self.address)
        self.assertNotEqual(first.public_key(), other.public_key())

    def test_invalid_addresses(self):
        for ip in ["0.0.0.0", "127.0.0.1", "169.254.0.1", "172.32.1.1", "example.com"]:
            with self.assertRaises(ValueError):
                ephemeral_identity(ip)

    def test_tls_handshake(self):
        tls, public = temporary_context(self.address)
        self.assertNotIn("PRIVATE KEY", public)
        verify_identity(tls, public, self.address)
        with self.assertRaises(ssl.SSLCertVerificationError):
            verify_identity(tls, public, "192.168.42.11")
        _, wrong = temporary_context(self.address)
        with self.assertRaises(ssl.SSLCertVerificationError):
            verify_identity(tls, wrong, self.address)
