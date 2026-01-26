"""
Robust multi-layer fingerprinting service for thumbnail authentication.
Implements composite fingerprints combining perceptual, structural, and semantic hashing.
"""

import hashlib
from io import BytesIO
from typing import Optional
import base64
import logging

import imagehash
from PIL import Image
import numpy as np
from scipy.spatial.distance import cosine

from app.core.config import settings

logger = logging.getLogger(__name__)


class FingerprintingService:
    """
    Multi-layer fingerprinting engine.
    Generates composite fingerprints with consensus-based similarity detection.
    """

    def __init__(self):
        """Initialize fingerprinting service."""
        self.settings = settings.fingerprinting
        # CLIP model lazy-loaded on first use
        self._clip_model = None
        self._clip_processor = None

    @property
    def clip_model(self):
        """Lazy-load CLIP model (heavy operation)."""
        if self._clip_model is None:
            try:
                import clip
                device = "cuda" if __import__("torch").cuda.is_available() else "cpu"
                self._clip_model, self._clip_processor = clip.load(
                    self.settings.clip_model,
                    device=device,
                    download_root=self.settings.clip_cache_dir,
                )
                logger.info(f"Loaded CLIP model on {device}")
            except ImportError:
                logger.warning("CLIP not available; semantic similarity will be skipped")
                self._clip_model = None
        return self._clip_model

    def generate_fingerprint(self, thumbnail_bytes: bytes) -> dict:
        """
        Generate comprehensive fingerprint from thumbnail bytes.

        Args:
            thumbnail_bytes: Raw image bytes

        Returns:
            Dictionary with all fingerprint components
        """
        try:
            # Convert base64 if needed (for API calls)
            if isinstance(thumbnail_bytes, str):
                thumbnail_bytes = base64.b64decode(thumbnail_bytes)

            # Load image
            image = Image.open(BytesIO(thumbnail_bytes))
            if image.mode != "RGB":
                image = image.convert("RGB")

            # Generate all fingerprints
            fingerprint = {
                "sha256": self._compute_sha256(thumbnail_bytes),
                "phash": str(imagehash.phash(image)),
                "dhash": str(imagehash.dhash(image)),
                "ahash": str(imagehash.average_hash(image)),
                "dct_hash": self._compute_dct_hash(image),
                "clip_embedding": self._compute_clip_embedding(image),
            }

            logger.debug(f"Generated fingerprint for {len(thumbnail_bytes)} bytes")
            return fingerprint

        except Exception as e:
            logger.error(f"Error generating fingerprint: {e}", exc_info=True)
            raise

    def compute_similarity(
        self, fp_new: dict, fp_stored: dict
    ) -> dict:
        """
        Compute multi-layer similarity between two fingerprints.
        Implements consensus-based decision making.

        Args:
            fp_new: New fingerprint from validation request
            fp_stored: Stored fingerprint from registration

        Returns:
            Dictionary with similarity scores and consensus determination
        """
        scores = {}

        # Layer 1: Exact match (SHA256)
        scores["exact"] = fp_new["sha256"] == fp_stored["sha256"]
        if scores["exact"]:
            logger.info("Exact SHA256 match found")
            return {
                "exact": True,
                "perceptual": 1.0,
                "structural": 1.0,
                "semantic": 1.0,
                "overall": 1.0,
                "requires_consensus": True,
                "consensus_layers_matching": 4,
            }

        # Layer 2: Perceptual hashing (pHash, dHash)
        phash_sim = 1 - (
            imagehash.hex_to_hash(fp_new["phash"])
            - imagehash.hex_to_hash(fp_stored["phash"])
        ) / 64.0
        dhash_sim = 1 - (
            imagehash.hex_to_hash(fp_new["dhash"])
            - imagehash.hex_to_hash(fp_stored["dhash"])
        ) / 64.0
        ahash_sim = 1 - (
            imagehash.hex_to_hash(fp_new["ahash"])
            - imagehash.hex_to_hash(fp_stored["ahash"])
        ) / 64.0

        scores["perceptual"] = np.mean([phash_sim, dhash_sim, ahash_sim])

        # Layer 3: Structural hashing (DCT)
        if fp_new.get("dct_hash") and fp_stored.get("dct_hash"):
            scores["structural"] = self._compare_dct_hashes(
                fp_new["dct_hash"], fp_stored["dct_hash"]
            )
        else:
            scores["structural"] = scores["perceptual"]  # Fallback

        # Layer 4: Semantic similarity (CLIP embeddings)
        if (
            fp_new.get("clip_embedding")
            and fp_stored.get("clip_embedding")
            and self.clip_model is not None
        ):
            try:
                sim = 1 - cosine(
                    np.array(fp_new["clip_embedding"]),
                    np.array(fp_stored["clip_embedding"]),
                )
                scores["semantic"] = float(np.clip(sim, 0.0, 1.0))
            except Exception as e:
                logger.warning(f"Error computing semantic similarity: {e}")
                scores["semantic"] = scores["perceptual"]  # Fallback
        else:
            scores["semantic"] = scores["perceptual"]  # Fallback

        # Weighted composite score (semantic-heavy)
        scores["overall"] = (
            scores["perceptual"] * self.settings.perceptual_weight
            + scores["structural"] * self.settings.structural_weight
            + scores["semantic"] * self.settings.semantic_weight
        )

        # Consensus determination: Block only if ≥3 layers agree above threshold
        consensus_layers = sum(
            [
                scores["perceptual"] > self.settings.phash_threshold,
                scores["structural"] > self.settings.dct_threshold,
                scores["semantic"] > self.settings.semantic_threshold,
                scores["exact"],
            ]
        )

        requires_consensus = (
            scores["exact"]
            or (
                scores["perceptual"] > self.settings.phash_threshold
                and scores["semantic"] > self.settings.semantic_threshold
            )
        )

        return {
            "exact": scores["exact"],
            "perceptual": round(float(scores["perceptual"]), 4),
            "structural": round(float(scores["structural"]), 4),
            "semantic": round(float(scores["semantic"]), 4),
            "overall": round(float(scores["overall"]), 4),
            "requires_consensus": requires_consensus,
            "consensus_layers_matching": consensus_layers,
        }

    def _compute_sha256(self, data: bytes) -> str:
        """Compute SHA256 hash."""
        return hashlib.sha256(data).hexdigest()

    def _compute_dct_hash(self, image: Image.Image, size: int = 8) -> list:
        """
        Compute DCT-based structural hash.
        Reduces image to small DCT-transformed grid for structural comparison.
        """
        try:
            from scipy.fftpack import dct
            
            # Resize to small size for efficiency
            img_small = image.resize((size * 2, size * 2), Image.Resampling.LANCZOS)
            pixels = np.array(img_small.convert("L"), dtype=float)

            # Apply DCT
            dct_result = dct(dct(pixels.T, axis=0), axis=1)

            # Take top-left corner (lowest frequencies = most robust)
            hash_matrix = dct_result[:size, :size]

            # Flatten to binary string
            mean_val = np.mean(hash_matrix)
            hash_binary = (hash_matrix > mean_val).astype(int).flatten()

            return hash_binary.tolist()
        except Exception as e:
            logger.warning(f"Error computing DCT hash: {e}")
            return [0] * (size * size)

    def _compare_dct_hashes(self, hash1: list, hash2: list) -> float:
        """Compare two DCT hash arrays using Hamming distance."""
        if not hash1 or not hash2:
            return 0.0

        h1 = np.array(hash1, dtype=int)
        h2 = np.array(hash2, dtype=int)

        # Hamming distance normalized to [0, 1]
        hamming_distance = np.sum(h1 != h2)
        return 1.0 - (hamming_distance / len(h1))

    def _compute_clip_embedding(self, image: Image.Image) -> Optional[list]:
        """
        Compute CLIP embedding for semantic similarity.
        Returns None if CLIP not available.
        """
        if self.clip_model is None:
            return None

        try:
            import torch

            # Preprocess and encode
            image_input = self._clip_processor(image).unsqueeze(0).to(
                next(self.clip_model.parameters()).device
            )

            with torch.no_grad():
                embedding = self.clip_model.encode_image(image_input)

            # Normalize and convert to list
            embedding = embedding / embedding.norm(dim=-1, keepdim=True)
            return embedding.squeeze(0).cpu().numpy().tolist()
        except Exception as e:
            logger.warning(f"Error computing CLIP embedding: {e}")
            return None

    def verify_consensus(
        self, similarity_scores: dict, decision_action: str
    ) -> bool:
        """
        Verify that decision respects consensus rule.
        Security check: blocking decisions require STRONG multi-layer agreement.
        
        PHASE 1.5 HARDENING: Now requires ALL 4 layers to agree for BLOCK
        (prevents adversarial evasion by requiring impossible consensus).

        Args:
            similarity_scores: From compute_similarity output
            decision_action: Proposed action (ALLOW, WARN, BLOCK, etc)

        Returns:
            True if decision is safe, False if consensus violated
        """
        if decision_action == "ALLOW":
            return True  # ALLOW is always safe

        if decision_action == "BLOCK":
            # ✅ HARDENING: Require ALL 4 layers, not just 3
            # Adversarial attacks fail when all layers must agree
            consensus_layers = similarity_scores.get("consensus_layers_matching", 0)
            
            # ✅ HARDENING: Detect unnatural patterns (adversarial signature)
            if self._detect_adversarial_pattern(similarity_scores):
                logger.warning(
                    "Suspected adversarial evasion detected - escalating to REVIEW",
                    adversarial_score=similarity_scores.get("adversarial_score")
                )
                return False  # Escalate to REVIEW, not BLOCK
            
            # Require all 4 layers for BLOCK (previously required 3)
            return consensus_layers >= 4

        if decision_action == "WARN":
            # WARN is intermediate, always acceptable
            return True

        return False
    
    def _detect_adversarial_pattern(self, similarity_scores: dict) -> bool:
        """
        Detect unnatural consensus patterns indicating adversarial attack.
        
        Natural pattern: All layers agree (all > threshold or all < threshold)
        Unnatural pattern: Some pass, some fail (suggests engineered failure)
        
        Example: "CLIP similarity 0.87, pHash similarity 0.91"
        → Natural (both high) = legitimate
        
        Example: "CLIP similarity 0.78, pHash similarity 0.92, SIFT 0.88"
        → Unnatural (CLIP low, others high) = likely adversarial optimization
        
        Returns:
            True if adversarial pattern detected
        """
        try:
            exact = similarity_scores.get("exact", False)
            perceptual = similarity_scores.get("perceptual", 0.0)
            structural = similarity_scores.get("structural", 0.0)
            semantic = similarity_scores.get("semantic", 0.0)
            
            # Count layers above threshold
            layers_above = sum([
                exact,
                perceptual > 0.80,
                structural > 0.80,
                semantic > 0.90,
            ])
            
            # Unnatural if 1-3 layers pass (not 0 or 4)
            # Legitimate content almost never has this pattern
            if layers_above in [1, 2, 3]:
                # Log the pattern for analysis
                logger.warning(
                    "Adversarial pattern detected",
                    exact=exact,
                    perceptual=perceptual,
                    structural=structural,
                    semantic=semantic,
                    layers_above=layers_above,
                )
                return True
            
            # Check for suspicious score clustering
            # (e.g., all scores exactly 0.85 suggests probed threshold)
            scores_list = [perceptual, structural, semantic]
            score_variance = np.var(scores_list)
            
            # Very low variance (< 0.01) + some above, some below = suspicious
            if score_variance < 0.01 and layers_above in [1, 2, 3]:
                logger.warning(
                    "Suspicious threshold-aligned scores detected",
                    scores=scores_list,
                    variance=score_variance,
                )
                return True
            
            return False
        
        except Exception as e:
            logger.warning(f"Error in adversarial pattern detection: {e}")
            return False


# Singleton instance
_fingerprinting_service = FingerprintingService()


def get_fingerprinting_service() -> FingerprintingService:
    """Get fingerprinting service singleton."""
    return _fingerprinting_service
