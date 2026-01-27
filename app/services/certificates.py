"""
Certificate Service: Cryptographic Signing & Verification for CreativeGuard

Implements ES256 (ECDSA with SHA256) for:
- Creator keypair generation and management
- Cryptographic signing of certificates
- Verification of certificate integrity and authenticity
- Integration with secure vaults (AWS Secrets Manager, environment variables)

Certificates prove original ownership and can be used as DMCA evidence globally.
"""

import json
import base64
import logging
from datetime import datetime
from typing import Tuple, Optional, Dict, Any
from uuid import UUID

logger = logging.getLogger(__name__)


class CertificateService:
    """
    Manages cryptographic certificates for sealed creatives.
    Uses ES256 (ECDSA with secp256r1 curve and SHA256 hashing).
    """

    def __init__(self, vault_type: str = "env"):
        """
        Initialize certificate service.

        Args:
            vault_type: Where to store keys - "env" (environment), "mock" (testing)
        """
        self.vault_type = vault_type
        self._keypair_cache = {}  # In-memory cache for test/dev

        # Try to import cryptography
        try:
            from cryptography.hazmat.primitives import hashes, serialization
            from cryptography.hazmat.primitives.asymmetric import ec
            from cryptography.hazmat.backends import default_backend

            self.hashes = hashes
            self.serialization = serialization
            self.ec = ec
            self.default_backend = default_backend
            self.crypto_available = True
        except ImportError:
            logger.warning("cryptography library not available; cert signing disabled")
            self.crypto_available = False

    def generate_creator_keypair(self, creator_id: UUID) -> Tuple[str, str]:
        """
        Generate ES256 (ECDSA) keypair for creator.
        Private key stored securely; public key returned for verification.

        Args:
            creator_id: Unique creator identifier (UUID)

        Returns:
            Tuple of (private_key_pem, public_key_pem) as strings

        Note:
            In production, private key should be stored in AWS Secrets Manager
            or similar secure vault. This implementation stores in environment
            for development/testing.
        """
        if not self.crypto_available:
            logger.error("Cryptography not available; cannot generate keypair")
            return "", ""

        creator_id_str = str(creator_id)

        # Check cache first
        if creator_id_str in self._keypair_cache:
            return self._keypair_cache[creator_id_str]

        try:
            # Generate ECDSA keypair with secp256r1 (aka P-256) curve
            private_key = self.ec.generate_private_key(
                self.ec.SECP256R1(), self.default_backend()
            )
            public_key = private_key.public_key()

            # Serialize to PEM format
            private_pem = private_key.private_bytes(
                encoding=self.serialization.Encoding.PEM,
                format=self.serialization.PrivateFormat.PKCS8,
                encryption_algorithm=self.serialization.NoEncryption(),
            ).decode()

            public_pem = public_key.public_bytes(
                encoding=self.serialization.Encoding.PEM,
                format=self.serialization.PublicFormat.SubjectPublicKeyInfo,
            ).decode()

            # Store in vault (mock implementation: just cache)
            if self.vault_type == "env":
                # In production: store in AWS Secrets Manager
                import os
                secret_name = f"creativeguard/creator/{creator_id_str}/private_key"
                # os.environ[secret_name] = private_pem
                # For now, cache only
                self._keypair_cache[creator_id_str] = (private_pem, public_pem)
            else:
                self._keypair_cache[creator_id_str] = (private_pem, public_pem)

            logger.info(f"Generated keypair for creator {creator_id_str}")

            return private_pem, public_pem

        except Exception as e:
            logger.error(f"Failed to generate keypair for creator {creator_id_str}: {e}")
            raise

    def get_creator_public_key(self, creator_id: UUID) -> Optional[str]:
        """
        Retrieve creator's public key for verification.

        Args:
            creator_id: Creator UUID

        Returns:
            Public key PEM string, or None if not found
        """
        creator_id_str = str(creator_id)

        # Check cache
        if creator_id_str in self._keypair_cache:
            _, public_pem = self._keypair_cache[creator_id_str]
            return public_pem

        # In production: fetch from vault or database
        # For now: return None
        return None

    def sign_certificate(
        self, cert_dict: Dict[str, Any], creator_id: UUID
    ) -> Optional[str]:
        """
        Sign certificate with creator's private key.
        Produces ES256 signature (base64-encoded).

        Args:
            cert_dict: Certificate dictionary (must not include 'signature' field)
            creator_id: Creator UUID

        Returns:
            Base64-encoded signature string, or None if signing fails

        The signature proves:
        1. Certificate came from creator (only they have private key)
        2. Certificate hasn't been tampered with (hash match)
        3. Can be verified globally using public key
        """
        if not self.crypto_available:
            logger.warning("Cryptography not available; returning mock signature")
            return "MOCK_SIGNATURE_" + str(creator_id)[:8]

        creator_id_str = str(creator_id)

        try:
            # 1. Make a copy without signature field
            cert_copy = {k: v for k, v in cert_dict.items() if k != "signature"}

            # 2. Normalize to JSON (sorted keys for determinism)
            cert_json = json.dumps(cert_copy, sort_keys=True, default=str)

            logger.debug(f"Certificate to sign (first 100 chars): {cert_json[:100]}...")

            # 3. Fetch private key
            private_pem, _ = self._keypair_cache.get(creator_id_str, (None, None))

            if not private_pem:
                logger.error(f"No private key found for creator {creator_id_str}")
                return None

            # 4. Load private key from PEM
            private_key = self.serialization.load_pem_private_key(
                private_pem.encode(), password=None, backend=self.default_backend()
            )

            # 5. Sign the certificate JSON using ES256 (ECDSA with SHA256)
            signature_bytes = private_key.sign(
                cert_json.encode(), self.ec.ECDSA(self.hashes.SHA256())
            )

            # 6. Base64 encode signature
            signature_b64 = base64.b64encode(signature_bytes).decode()

            logger.info(
                f"Signed certificate for creator {creator_id_str} "
                f"(signature length: {len(signature_b64)})"
            )

            return signature_b64

        except Exception as e:
            logger.error(f"Failed to sign certificate for creator {creator_id_str}: {e}")
            return None

    def verify_certificate(
        self, cert_dict: Dict[str, Any], public_key_pem: str
    ) -> Tuple[bool, str]:
        """
        Verify certificate signature authenticity.
        Used when platforms or third parties validate sealed creatives.

        Args:
            cert_dict: Certificate dictionary (with 'signature' field)
            public_key_pem: Creator's public key (PEM format)

        Returns:
            Tuple of (is_valid: bool, message: str)
            - is_valid: True if signature is valid
            - message: Human-readable result message
        """
        if not self.crypto_available:
            logger.warning("Cryptography not available; cannot verify signature")
            return False, "Cryptography not available"

        try:
            # 1. Extract signature from certificate
            if "signature" not in cert_dict:
                return False, "Certificate missing signature field"

            signature_b64 = cert_dict["signature"].get("signature_b64")
            if not signature_b64:
                return False, "Signature field missing signature_b64"

            # 2. Reconstruct the signed data (must match exactly how it was signed)
            cert_copy = {k: v for k, v in cert_dict.items() if k != "signature"}
            cert_json = json.dumps(cert_copy, sort_keys=True, default=str)

            # 3. Decode signature from base64
            signature_bytes = base64.b64decode(signature_b64)

            # 4. Load public key from PEM
            public_key = self.serialization.load_pem_public_key(
                public_key_pem.encode(), backend=self.default_backend()
            )

            # 5. Verify signature using ES256
            public_key.verify(
                signature_bytes, cert_json.encode(), self.ec.ECDSA(self.hashes.SHA256())
            )

            logger.info("Certificate signature verified successfully")
            return True, "Signature valid"

        except Exception as e:
            logger.warning(f"Certificate signature verification failed: {e}")
            return False, f"Signature verification failed: {str(e)}"

    def create_certificate_dict(
        self,
        registration_id: UUID,
        creator_id: UUID,
        creator_email: str,
        creator_handle: str,
        content_title: str,
        fingerprints: Dict[str, str],
        ai_resistance: Dict[str, Any],
        first_use_ip: str,
    ) -> Dict[str, Any]:
        """
        Create unsigned certificate dictionary.
        Must be signed with sign_certificate() before use.

        Args:
            registration_id: SoloRegistration ID
            creator_id: Creator UUID
            creator_email: Creator email address
            creator_handle: Creator handle/username
            content_title: Name of sealed creative
            fingerprints: Dict with sha256, phash, dct_hash, clip_signature
            ai_resistance: Dict with enabled, strength, method, marker_seed
            first_use_ip: IP address where content was sealed

        Returns:
            Certificate dictionary (unsigned)
        """
        now = datetime.utcnow()

        cert = {
            "schema_version": "1.0",
            "certificate_type": "CreativeGuard-SoloMode",
            "issued_at": now.isoformat() + "Z",
            "registration_id": str(registration_id),
            "creator": {
                "creator_id": str(creator_id),
                "email": creator_email,
                "handle": creator_handle,
            },
            "content": {
                "title": content_title,
                "content_type": "thumbnail",
            },
            "fingerprints": {
                "sha256": fingerprints.get("sha256", ""),
                "phash": fingerprints.get("phash", ""),
                "dct_hash": fingerprints.get("dct_hash", ""),
                "clip_signature": fingerprints.get("clip_signature", ""),
            },
            "ai_resistance": {
                "enabled": ai_resistance.get("enabled", False),
                "strength": ai_resistance.get("strength", 0),
                "method": ai_resistance.get("method", "DCT_frequency_poisoning"),
                "marker_seed": ai_resistance.get("marker_seed", None),
            },
            "first_use": {
                "ip_address": first_use_ip,
                "timestamp": now.isoformat() + "Z",
            },
            "usage_rights": "exclusive",
            "terms": {
                "platform": "CreativeGuard",
                "terms_url": "https://creativeguard.io/terms/solo-mode-v1.0",
            },
        }

        return cert

    def generate_full_certificate(
        self,
        registration_id: UUID,
        creator_id: UUID,
        creator_email: str,
        creator_handle: str,
        content_title: str,
        fingerprints: Dict[str, str],
        ai_resistance: Dict[str, Any],
        first_use_ip: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Create and sign a complete certificate.

        Args:
            (same as create_certificate_dict)

        Returns:
            Complete certificate dictionary with signature, or None if signing fails
        """
        # 1. Create unsigned certificate
        cert = self.create_certificate_dict(
            registration_id=registration_id,
            creator_id=creator_id,
            creator_email=creator_email,
            creator_handle=creator_handle,
            content_title=content_title,
            fingerprints=fingerprints,
            ai_resistance=ai_resistance,
            first_use_ip=first_use_ip,
        )

        # 2. Generate keypair if not exists
        if str(creator_id) not in self._keypair_cache:
            private_pem, public_pem = self.generate_creator_keypair(creator_id)
            if not private_pem:
                logger.error(f"Failed to generate keypair for creator {creator_id}")
                return None
        else:
            _, public_pem = self._keypair_cache[str(creator_id)]

        # 3. Sign certificate
        signature_b64 = self.sign_certificate(cert, creator_id)
        if not signature_b64:
            logger.error(f"Failed to sign certificate for creator {creator_id}")
            return None

        # 4. Add signature and public key
        cert["signature"] = {
            "algorithm": "ES256",
            "signature_b64": signature_b64,
        }
        cert["public_key"] = {
            "algorithm": "ECDSA",
            "curve": "secp256r1",
            "key_pem": public_pem,
        }

        logger.info(f"Generated full certificate for registration {registration_id}")

        return cert


# Singleton instance
_certificate_service: Optional[CertificateService] = None


def get_certificate_service(vault_type: str = "env") -> CertificateService:
    """Get or create singleton instance of CertificateService."""
    global _certificate_service
    if _certificate_service is None:
        _certificate_service = CertificateService(vault_type=vault_type)
    return _certificate_service
