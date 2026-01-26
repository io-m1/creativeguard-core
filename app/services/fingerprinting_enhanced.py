"""
Advanced fingerprinting with adversarial hardening.
Includes ensemble methods, noise injection for probing resistance, and SIFT.
"""

import hashlib
from io import BytesIO
from typing import Optional, List, Tuple
import base64
import logging
import random

import imagehash
from PIL import Image
import numpy as np
from scipy.spatial.distance import cosine

from app.core.config import settings

logger = logging.getLogger(__name__)


class AdversarialHardeningMixin:
    """
    Mixin for adversarial robustness enhancements.
    Implements noise injection and ensemble methods.
    """

    @staticmethod
    def add_random_noise_to_threshold(
        base_threshold: float, noise_range: float = 0.02
    ) -> float:
        """
        Add random noise to similarity thresholds to prevent probing attacks.
        Attackers can't optimize against fixed thresholds if they vary.
        
        Args:
            base_threshold: Base similarity threshold (e.g., 0.85)
            noise_range: Random variation range (default ±2%)
            
        Returns:
            Noisy threshold value
        """
        noise = random.uniform(-noise_range, noise_range)
        noisy = base_threshold + noise
        return max(0.0, min(1.0, noisy))

    @staticmethod
    def ensemble_fingerprints(fingerprints: List[dict]) -> dict:
        """
        Ensemble multiple fingerprints for robustness.
        Useful when processing multiple transforms of same image.
        
        Args:
            fingerprints: List of individual fingerprints
            
        Returns:
            Aggregated ensemble fingerprint
        """
        if not fingerprints:
            return {}

        # Aggregate perceptual hashes
        phashes = [imagehash.hex_to_hash(fp.get("phash", "")) for fp in fingerprints]
        # Take majority hash
        from collections import Counter
        phash_votes = Counter([str(h) for h in phashes])
        ensemble_phash = phash_votes.most_common(1)[0][0]

        # Average embeddings
        embeddings = [
            np.array(fp.get("clip_embedding", []))
            for fp in fingerprints
            if fp.get("clip_embedding")
        ]
        ensemble_embedding = (
            np.mean(embeddings, axis=0).tolist() if embeddings else []
        )

        return {
            "sha256": fingerprints[0].get("sha256"),  # SHA256 doesn't ensemble
            "phash": ensemble_phash,
            "dhash": Counter(
                [fp.get("dhash") for fp in fingerprints]
            ).most_common(1)[0][0],
            "clip_embedding": ensemble_embedding,
            "ensemble_count": len(fingerprints),
        }


class SIFTFingerprintingMixin:
    """
    Mixin for SIFT (Scale-Invariant Feature Transform) support.
    Provides structural keypoint-based fingerprinting for additional robustness.
    """

    @staticmethod
    def compute_sift_fingerprint(image: Image.Image) -> Optional[dict]:
        """
        Compute SIFT keypoint-based fingerprint.
        Robust to rotation, scaling, and minor distortions.
        
        Args:
            image: PIL Image
            
        Returns:
            SIFT fingerprint or None if not available
        """
        try:
            import cv2
            
            # Convert to numpy array for OpenCV
            img_array = np.array(image.convert("RGB"))
            # OpenCV expects BGR
            img_bgr = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
            
            # Detect SIFT features
            sift = cv2.SIFT_create()
            kp, des = sift.detectAndCompute(img_bgr, None)
            
            if des is None:
                logger.warning("SIFT: No descriptors found")
                return None
            
            # Summarize descriptors (average + variance)
            return {
                "keypoint_count": len(kp),
                "descriptor_mean": des.mean(axis=0).tolist(),
                "descriptor_std": des.std(axis=0).tolist(),
                "descriptor_hash": hashlib.sha256(
                    des.astype(np.uint8).tobytes()
                ).hexdigest(),
            }
        except ImportError:
            logger.debug("OpenCV not available for SIFT")
            return None
        except Exception as e:
            logger.warning(f"Error computing SIFT: {e}")
            return None

    @staticmethod
    def compare_sift_fingerprints(
        sift1: Optional[dict],
        sift2: Optional[dict],
        threshold: float = 0.85,
    ) -> float:
        """
        Compare two SIFT fingerprints.
        
        Args:
            sift1: First SIFT fingerprint
            sift2: Second SIFT fingerprint
            threshold: Similarity threshold
            
        Returns:
            Similarity score [0, 1]
        """
        if not sift1 or not sift2:
            return 0.0
        
        if sift1.get("keypoint_count", 0) < 10 or sift2.get("keypoint_count", 0) < 10:
            logger.debug("Insufficient keypoints for SIFT comparison")
            return 0.0
        
        # Compare descriptor statistics
        mean1 = np.array(sift1.get("descriptor_mean", []))
        mean2 = np.array(sift2.get("descriptor_mean", []))
        
        if len(mean1) == 0 or len(mean2) == 0:
            return 0.0
        
        # Cosine similarity of mean descriptors
        similarity = 1 - cosine(mean1, mean2)
        return float(np.clip(similarity, 0.0, 1.0))


class EnhancedFingerprintingService(AdversarialHardeningMixin, SIFTFingerprintingMixin):
    """
    Enhanced fingerprinting service with adversarial hardening and SIFT support.
    Production-grade robustness against evasion attacks.
    """

    def __init__(self):
        """Initialize enhanced fingerprinting service."""
        self.settings = settings.fingerprinting
        self._clip_model = None
        self._clip_processor = None
        # Dynamic thresholds with noise injection enabled
        self.enable_noise_injection = True

    @property
    def clip_model(self):
        """Lazy-load CLIP model."""
        if self._clip_model is None:
            try:
                import clip
                import torch
                
                device = "cuda" if torch.cuda.is_available() else "cpu"
                self._clip_model, self._clip_processor = clip.load(
                    self.settings.clip_model,
                    device=device,
                    download_root=self.settings.clip_cache_dir,
                )
                logger.info(f"Loaded CLIP model on {device}")
            except ImportError:
                logger.warning("CLIP not available")
                self._clip_model = None
        return self._clip_model

    def generate_fingerprint(self, thumbnail_bytes: bytes) -> dict:
        """
        Generate enhanced fingerprint with all layers.
        
        Args:
            thumbnail_bytes: Raw image bytes
            
        Returns:
            Comprehensive fingerprint dictionary
        """
        try:
            if isinstance(thumbnail_bytes, str):
                thumbnail_bytes = base64.b64decode(thumbnail_bytes)

            image = Image.open(BytesIO(thumbnail_bytes))
            if image.mode != "RGB":
                image = image.convert("RGB")

            # Multi-layer fingerprinting
            fingerprint = {
                "sha256": self._compute_sha256(thumbnail_bytes),
                "phash": str(imagehash.phash(image, hash_size=16)),  # Enhanced precision
                "dhash": str(imagehash.dhash(image, hash_size=16)),
                "ahash": str(imagehash.average_hash(image, hash_size=16)),
                "phash_variance": str(imagehash.phash_simple(image)),  # Alternative
                "dct_hash": self._compute_dct_hash(image, size=16),  # Higher precision
                "clip_embedding": self._compute_clip_embedding(image),
                "sift": self.compute_sift_fingerprint(image),  # Structural robustness
                "timestamp": self._get_timestamp(),
            }

            logger.debug(
                f"Generated enhanced fingerprint ({len(thumbnail_bytes)} bytes, "
                f"SIFT:{fingerprint['sift'] is not None})"
            )
            return fingerprint

        except Exception as e:
            logger.error(f"Error generating fingerprint: {e}", exc_info=True)
            raise

    def compute_similarity(self, fp_new: dict, fp_stored: dict) -> dict:
        """
        Compute multi-layer similarity with adversarial hardening.
        
        Args:
            fp_new: New fingerprint
            fp_stored: Stored fingerprint
            
        Returns:
            Similarity scores and consensus determination
        """
        scores = {}

        # Layer 1: Exact match (SHA256)
        exact_match = fp_new["sha256"] == fp_stored["sha256"]
        if exact_match:
            logger.info("Exact SHA256 match detected")
            return self._make_exact_match_response()

        # Layer 2: Perceptual hashing (enhanced)
        scores["phash"] = self._compare_hashes(
            imagehash.hex_to_hash(fp_new["phash"]),
            imagehash.hex_to_hash(fp_stored["phash"]),
        )
        scores["dhash"] = self._compare_hashes(
            imagehash.hex_to_hash(fp_new["dhash"]),
            imagehash.hex_to_hash(fp_stored["dhash"]),
        )
        scores["ahash"] = self._compare_hashes(
            imagehash.hex_to_hash(fp_new["ahash"]),
            imagehash.hex_to_hash(fp_stored["ahash"]),
        )
        scores["perceptual"] = np.mean(
            [scores["phash"], scores["dhash"], scores["ahash"]]
        )

        # Layer 3: Structural (DCT + SIFT)
        scores["dct"] = self._compare_dct_hashes(
            fp_new.get("dct_hash", []),
            fp_stored.get("dct_hash", []),
        )
        scores["sift"] = self.compare_sift_fingerprints(
            fp_new.get("sift"), fp_stored.get("sift")
        )
        scores["structural"] = np.mean([scores["dct"], scores["sift"]])

        # Layer 4: Semantic (CLIP)
        scores["semantic"] = self._compute_semantic_similarity(
            fp_new.get("clip_embedding"),
            fp_stored.get("clip_embedding"),
        )

        # Compute weighted score with dynamic thresholds
        phash_threshold = (
            self.add_random_noise_to_threshold(self.settings.phash_threshold)
            if self.enable_noise_injection
            else self.settings.phash_threshold
        )
        semantic_threshold = (
            self.add_random_noise_to_threshold(self.settings.semantic_threshold)
            if self.enable_noise_injection
            else self.settings.semantic_threshold
        )

        # Consensus: Block if exact match OR (perceptual > phash_threshold AND semantic > semantic_threshold)
        consensus_agreement = sum(
            [
                exact_match,
                scores["perceptual"] > phash_threshold,
                scores["structural"] > 0.80,
                scores["semantic"] > semantic_threshold,
            ]
        )

        return {
            "exact": exact_match,
            "phash": round(float(scores["phash"]), 4),
            "dhash": round(float(scores["dhash"]), 4),
            "dct": round(float(scores["dct"]), 4),
            "sift": round(float(scores["sift"]), 4),
            "perceptual": round(float(scores["perceptual"]), 4),
            "structural": round(float(scores["structural"]), 4),
            "semantic": round(float(scores["semantic"]), 4),
            "overall": round(
                float(
                    scores["perceptual"] * 0.25
                    + scores["structural"] * 0.25
                    + scores["semantic"] * 0.50
                ),
                4,
            ),
            "consensus_agreement": consensus_agreement,
            "requires_consensus": (
                exact_match
                or (
                    scores["perceptual"] > phash_threshold
                    and scores["semantic"] > semantic_threshold
                )
            ),
            "used_dynamic_thresholds": self.enable_noise_injection,
        }

    def _compare_hashes(
        self, hash1: imagehash.ImageHash, hash2: imagehash.ImageHash
    ) -> float:
        """Compare two image hashes using Hamming distance."""
        if not hash1 or not hash2:
            return 0.0
        
        try:
            distance = hash1 - hash2
            # Convert to similarity (0-1)
            similarity = 1.0 - (distance / 64.0)
            return max(0.0, min(1.0, float(similarity)))
        except Exception:
            return 0.0

    def _compute_dct_hash(self, image: Image.Image, size: int = 16) -> list:
        """Compute DCT-based structural hash with higher precision."""
        try:
            from scipy.fftpack import dct
            
            img_small = image.resize((size * 2, size * 2), Image.Resampling.LANCZOS)
            pixels = np.array(img_small.convert("L"), dtype=float)

            dct_result = dct(dct(pixels.T, axis=0), axis=1)
            hash_matrix = dct_result[:size, :size]

            mean_val = np.mean(hash_matrix)
            hash_binary = (hash_matrix > mean_val).astype(int).flatten()

            return hash_binary.tolist()
        except Exception as e:
            logger.warning(f"Error computing DCT hash: {e}")
            return [0] * (size * size)

    def _compare_dct_hashes(self, hash1: list, hash2: list) -> float:
        """Compare DCT hashes using Hamming distance."""
        if not hash1 or not hash2 or len(hash1) != len(hash2):
            return 0.0

        h1, h2 = np.array(hash1), np.array(hash2)
        hamming = np.sum(h1 != h2)
        return 1.0 - (hamming / len(h1))

    def _compute_semantic_similarity(
        self, embedding1: Optional[list], embedding2: Optional[list]
    ) -> float:
        """Compute semantic similarity using CLIP embeddings."""
        if not embedding1 or not embedding2:
            return 0.0

        try:
            e1 = np.array(embedding1)
            e2 = np.array(embedding2)
            similarity = 1 - cosine(e1, e2)
            return float(np.clip(similarity, 0.0, 1.0))
        except Exception as e:
            logger.warning(f"Error computing semantic similarity: {e}")
            return 0.0

    def _compute_clip_embedding(self, image: Image.Image) -> Optional[list]:
        """Compute CLIP embedding with device support."""
        if self.clip_model is None:
            return None

        try:
            import torch
            
            image_input = self._clip_processor(image).unsqueeze(0).to(
                next(self.clip_model.parameters()).device
            )

            with torch.no_grad():
                embedding = self.clip_model.encode_image(image_input)

            embedding = embedding / embedding.norm(dim=-1, keepdim=True)
            return embedding.squeeze(0).cpu().numpy().tolist()
        except Exception as e:
            logger.warning(f"Error computing CLIP embedding: {e}")
            return None

    def _compute_sha256(self, data: bytes) -> str:
        """Compute SHA256 hash."""
        return hashlib.sha256(data).hexdigest()

    def _make_exact_match_response(self) -> dict:
        """Create response for exact match."""
        return {
            "exact": True,
            "phash": 1.0,
            "dhash": 1.0,
            "dct": 1.0,
            "sift": 1.0,
            "perceptual": 1.0,
            "structural": 1.0,
            "semantic": 1.0,
            "overall": 1.0,
            "consensus_agreement": 4,
            "requires_consensus": True,
            "used_dynamic_thresholds": False,
        }

    @staticmethod
    def _get_timestamp() -> str:
        """Get ISO timestamp."""
        from datetime import datetime, timezone
        return datetime.now(timezone.utc).isoformat()

    def verify_consensus(
        self, similarity_scores: dict, decision_action: str
    ) -> bool:
        """
        Verify decision respects consensus rule (security-critical).
        
        Args:
            similarity_scores: From compute_similarity
            decision_action: ALLOW, WARN, BLOCK, REVIEW
            
        Returns:
            True if decision safe, False if violated
        """
        if decision_action in ["ALLOW", "REVIEW"]:
            return True

        if decision_action == "BLOCK":
            # BLOCK requires consensus agreement
            agreement = similarity_scores.get("consensus_agreement", 0)
            return agreement >= 3

        if decision_action == "WARN":
            return True

        return False


# Singleton
_enhanced_service = EnhancedFingerprintingService()


def get_enhanced_fingerprinting_service() -> EnhancedFingerprintingService:
    """Get enhanced fingerprinting service singleton."""
    return _enhanced_service
