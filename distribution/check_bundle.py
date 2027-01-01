"""Start the packaged receiver on loopback and verify the shipped assets and TLS."""
import http.client
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile
import time

from identity import ephemeral_identity
from cryptography.hazmat.primitives import serialization

command = [str(Path(sys.argv[1]).resolve()), *sys.argv[2:]]
subprocess.run(command + ["--help"], timeout=45, check=True)
with tempfile.TemporaryDirectory() as directory:
    # The production quick start restricts auto-generated identities to LAN addresses.
    # The bundle test uses a separate private test certificate on loopback.
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    import ipaddress
    cert, key = ephemeral_identity("192.168.42.10")
    leaf = (x509.CertificateBuilder().subject_name(cert.subject).issuer_name(cert.issuer)
            .serial_number(x509.random_serial_number()).public_key(key.public_key())
            .not_valid_before(cert.not_valid_before_utc).not_valid_after(cert.not_valid_after_utc)
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
                           critical=False).sign(key, hashes.SHA256()))
    pem = Path(directory, "test.pem")
    pem.write_bytes(leaf.public_bytes(serialization.Encoding.PEM))
    private = Path(directory, "test.key")
    private.write_bytes(key.private_bytes(serialization.Encoding.PEM,
                                          serialization.PrivateFormat.PKCS8,
                                          serialization.NoEncryption()))
    args = command + ["--bind", "127.0.0.1", "--cert", str(pem), "--key", str(private)]
    subprocess.run(args + ["--check"], check=True, timeout=45)
    proc = subprocess.Popen(args)
    try:
        ctx = ssl.create_default_context(cafile=str(pem))
        for i in range(150):
            if proc.poll() is not None:
                raise RuntimeError("Packaged receiver exited early")
            try:
                client = http.client.HTTPSConnection("127.0.0.1", 8443, context=ctx, timeout=3)
                client.request("GET", "/")
                response = client.getresponse()
                assert response.status == 200 and b"phone.js" in response.read()
                client.close()
                break
            except ConnectionRefusedError:
                time.sleep(.1)
        else:
            raise RuntimeError("TLS startup failed")
        for url, expected in [("/", b"desktop.js"), ("/address.png", b"PNG"), ("/desktop.js", b"WebSocket")]:
            client = http.client.HTTPConnection("127.0.0.1", 8765, timeout=5)
            client.request("GET", url)
            response = client.getresponse()
            assert response.status == 200 and expected in response.read(), url
            client.close()
        print("Verified packaged HTTPS phone page, dashboard, script and QR")
    finally:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], check=False)
        else:
            proc.terminate()
        proc.wait(timeout=20)
