"""
Tests for multi-layer fingerprinting service.
Validates accuracy, consensus logic, and edge cases.
"""

import pytest
from app.services.fingerprinting import FingerprintingService


class TestFingerprintGeneration:
    """Test fingerprint generation across multiple hash types."""

    def test_generate_fingerprint_produces_all_layers(self, sample_image_bytes):
        """Verify all fingerprint layers are generated."""
        service = FingerprintingService()
        fingerprint = service.generate_fingerprint(sample_image_bytes)
        
        assert "sha256" in fingerprint
        assert "phash" in fingerprint
        assert "dhash" in fingerprint
        assert "ahash" in fingerprint
        assert "dct_hash" in fingerprint
        assert "clip_embedding" in fingerprint

    def test_sha256_consistency(self, sample_image_bytes):
        """SHA256 hashes should be consistent."""
        service = FingerprintingService()
        fp1 = service.generate_fingerprint(sample_image_bytes)
        fp2 = service.generate_fingerprint(sample_image_bytes)
        
        assert fp1["sha256"] == fp2["sha256"]
        assert len(fp1["sha256"]) == 64  # SHA256 hex length

    def test_phash_consistency(self, sample_image_bytes):
        """Perceptual hashes should be consistent for identical image."""
        service = FingerprintingService()
        fp1 = service.generate_fingerprint(sample_image_bytes)
        fp2 = service.generate_fingerprint(sample_image_bytes)
        
        assert fp1["phash"] == fp2["phash"]

    def test_fingerprint_differs_for_different_images(self, sample_image_bytes):
        """Different images should produce different fingerprints."""
        from PIL import Image
        from io import BytesIO
        
        service = FingerprintingService()
        
        # Original image
        fp1 = service.generate_fingerprint(sample_image_bytes)
        
        # Different image
        img2 = Image.new("RGB", (256, 256), color=(200, 100, 50))
        img2_bytes = BytesIO()
        img2.save(img2_bytes, format="PNG")
        fp2 = service.generate_fingerprint(img2_bytes.getvalue())
        
        # SHA256 should differ
        assert fp1["sha256"] != fp2["sha256"]
        # Perceptual hash might be similar but not identical
        assert fp1["phash"] != fp2["phash"]

    def test_handle_corrupted_image_gracefully(self):
        """Gracefully handle corrupted image bytes."""
        service = FingerprintingService()
        corrupted_bytes = b"not a valid image"
        
        with pytest.raises(Exception):
            service.generate_fingerprint(corrupted_bytes)

    def test_handle_base64_encoded_input(self, sample_image_bytes):
        """Accept base64-encoded image input."""
        import base64
        service = FingerprintingService()
        
        base64_input = base64.b64encode(sample_image_bytes).decode()
        fingerprint = service.generate_fingerprint(base64_input)
        
        assert fingerprint["sha256"]
        assert len(fingerprint["sha256"]) == 64


class TestFingerprintSimilarity:
    """Test similarity computation and consensus voting."""

    def test_identical_images_high_similarity(self, sample_image_bytes):
        """Identical images should have high similarity across all layers."""
        service = FingerprintingService()
        
        fp1 = service.generate_fingerprint(sample_image_bytes)
        fp2 = service.generate_fingerprint(sample_image_bytes)
        
        similarity = service.compute_similarity(fp1, fp2)
        
        assert similarity["sha256_match"] is True  # Exact match
        assert similarity["phash_similarity"] >= 0.95
        assert similarity["dhash_similarity"] >= 0.95

    def test_consensus_voting_logic(self):
        """Test consensus voting: block if ≥3 layers agree."""
        service = FingerprintingService()
        
        # Create mock fingerprints with high consensus
        fp1 = {
            "sha256": "abc123",
            "phash": "f000000000000000",
            "dhash": "f000000000000000",
            "ahash": "f000000000000000",
            "clip_embedding": [0.5] * 512,
        }
        
        fp2 = {
            "sha256": "abc123",  # Exact match
            "phash": "f000000000000000",
            "dhash": "f000000000000000",
            "ahash": "f000000000000000",
            "clip_embedding": [0.5] * 512,
        }
        
        similarity = service.compute_similarity(fp1, fp2)
        decision = service.verify_consensus(similarity)
        
        assert decision["consensus"] is True
        assert decision["agreement_count"] >= 3

    def test_consensus_failure_on_low_agreement(self):
        """Low agreement across layers should not block."""
        service = FingerprintingService()
        
        fp1 = {
            "sha256": "abc123",
            "phash": "f000000000000000",
            "dhash": "0000000000000001",  # Different
            "ahash": "0000000000000001",  # Different
            "clip_embedding": [0.1, 0.2, 0.3],
        }
        
        fp2 = {
            "sha256": "xyz789",  # Different
            "phash": "f000000000000000",
            "dhash": "f000000000000000",
            "ahash": "f000000000000000",
            "clip_embedding": [0.5] * 512,
        }
        
        similarity = service.compute_similarity(fp1, fp2)
        decision = service.verify_consensus(similarity)
        
        # Should not reach consensus for block
        assert decision["consensus"] is False or decision["agreement_count"] < 3


class TestFingerprintingEdgeCases:
    """Test edge cases and error handling."""

    def test_empty_image_bytes(self):
        """Handle empty image bytes gracefully."""
        service = FingerprintingService()
        
        with pytest.raises(Exception):
            service.generate_fingerprint(b"")

    def test_very_large_image(self):
        """Handle large images (resize if necessary)."""
        from PIL import Image
        from io import BytesIO
        
        service = FingerprintingService()
        
        # Create very large image (4K)
        large_img = Image.new("RGB", (4096, 4096), color=(100, 100, 100))
        img_bytes = BytesIO()
        large_img.save(img_bytes, format="PNG")
        
        # Should handle without memory issues
        fingerprint = service.generate_fingerprint(img_bytes.getvalue())
        assert fingerprint["sha256"]

    def test_different_image_formats(self):
        """Handle different image formats (JPG, PNG, GIF, WebP)."""
        from PIL import Image
        from io import BytesIO
        
        service = FingerprintingService()
        formats = ["PNG", "JPEG", "GIF"]
        
        fingerprints = []
        for fmt in formats:
            img = Image.new("RGB", (256, 256), color=(100, 100, 100))
            img_bytes = BytesIO()
            img.save(img_bytes, format=fmt)
            
            fp = service.generate_fingerprint(img_bytes.getvalue())
            assert fp["sha256"]
            fingerprints.append(fp)
        
        # Different formats of same image should have similar perceptual hashes
        assert fingerprints[0]["phash"] == fingerprints[1]["phash"]
