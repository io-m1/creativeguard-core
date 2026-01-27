"""
Dual Marker System: Robust + Fragile Signals
============================================

Implements two complementary marker layers:
1. ROBUST: Survives compression, AI processing - used for detection
2. FRAGILE: Breaks under AI denoise/inpaint - detects unauthorized rework

This dual approach makes reworking expensive: either markers break (flagged)
or they survive (detectable). Goal: Make unauthorized use "highly acknowledged and sensitive."
"""

import io
import json
import hashlib
import numpy as np
from typing import Tuple, Dict, Optional
from PIL import Image
import logging

logger = logging.getLogger(__name__)


class DualMarkerService:
    """Manages robust + fragile marker embedding and verification."""

    # Robust marker config - survives compression/processing
    ROBUST_CONFIG = {
        "layer": "dct_robust",
        "frequency_band": "mid",  # Mid-frequencies survive JPEG
        "amplitude_range": (0.01, 0.05),
        "survival_rate_target": 0.95,  # Expects 95%+ survival
    }

    # Fragile marker config - breaks under AI denoise/inpaint
    FRAGILE_CONFIG = {
        "layer": "frequency_fragile",
        "frequency_band": "high",  # High-freq noise breaks under denoise
        "amplitude_range": (0.02, 0.08),
        "survival_rate_target": 0.15,  # Expects <15% survival under inpaint
    }

    def __init__(self):
        self.robust_marker = RobustMarkerLayer()
        self.fragile_marker = FragileMarkerLayer()

    def embed_dual_markers(
        self, image_bytes: bytes, creator_id: str, strength: int = 5, seed: Optional[str] = None
    ) -> Tuple[bytes, Dict]:
        """
        Embed dual markers into image.

        Args:
            image_bytes: Input image JPEG/PNG
            creator_id: Creator ID for robust marker seed
            strength: Strength level 1-10 (affects both markers proportionally)
            seed: Optional seed for reproducibility

        Returns:
            (sealed_image_bytes, marker_metadata)
            marker_metadata includes both robust & fragile signal info
        """
        try:
            # Load image
            img = Image.open(io.BytesIO(image_bytes))
            if img.mode != "RGB":
                img = img.convert("RGB")
            img_array = np.array(img, dtype=np.float32) / 255.0

            # Generate seeds for reproducibility
            robust_seed = seed or hashlib.sha256(f"{creator_id}_robust".encode()).hexdigest()[:16]
            fragile_seed = seed or hashlib.sha256(f"{creator_id}_fragile".encode()).hexdigest()[:16]

            # Embed robust marker (for detection)
            img_array = self.robust_marker.embed(img_array, strength, robust_seed)
            logger.info(f"✓ Embedded robust marker (strength={strength})")

            # Embed fragile marker (to detect rework)
            img_array = self.fragile_marker.embed(img_array, strength, fragile_seed)
            logger.info(f"✓ Embedded fragile marker (strength={strength})")

            # Save sealed image
            img_sealed = Image.fromarray((img_array * 255).astype(np.uint8))
            sealed_bytes = io.BytesIO()
            img_sealed.save(sealed_bytes, format="JPEG", quality=95)
            sealed_image_bytes = sealed_bytes.getvalue()

            # Metadata for verification
            metadata = {
                "creator_id": creator_id,
                "robust_seed": robust_seed,
                "fragile_seed": fragile_seed,
                "strength": strength,
                "robust_config": self.ROBUST_CONFIG,
                "fragile_config": self.FRAGILE_CONFIG,
                "sealed_size_bytes": len(sealed_image_bytes),
            }

            return sealed_image_bytes, metadata

        except Exception as e:
            logger.error(f"Failed to embed dual markers: {e}")
            raise

    def verify_dual_markers(
        self, image_bytes: bytes, metadata: Dict
    ) -> Dict:
        """
        Verify both robust and fragile markers.

        Returns dict with:
        - robust_present: bool (survives compression - expected TRUE)
        - robust_correlation: float (signal strength 0-1)
        - fragile_present: bool (breaks under denoise - expected FALSE for clean)
        - fragile_correlation: float (residual signal)
        - verdict: str ("clean", "reworked", "suspicious")
        - rework_confidence: float (0-1, how likely image was reworked)
        """
        try:
            img = Image.open(io.BytesIO(image_bytes))
            if img.mode != "RGB":
                img = img.convert("RGB")
            img_array = np.array(img, dtype=np.float32) / 255.0

            # Verify robust marker
            robust_result = self.robust_marker.verify(
                img_array, metadata["robust_seed"], metadata["strength"]
            )

            # Verify fragile marker
            fragile_result = self.fragile_marker.verify(
                img_array, metadata["fragile_seed"], metadata["strength"]
            )

            # Determine verdict
            verdict, confidence = self._determine_verdict(robust_result, fragile_result)

            return {
                "robust_present": robust_result["present"],
                "robust_correlation": robust_result["correlation"],
                "fragile_present": fragile_result["present"],
                "fragile_correlation": fragile_result["correlation"],
                "verdict": verdict,
                "rework_confidence": confidence,
                "interpretation": self._interpret_result(robust_result, fragile_result),
            }

        except Exception as e:
            logger.error(f"Failed to verify dual markers: {e}")
            raise

    def _determine_verdict(self, robust: Dict, fragile: Dict) -> Tuple[str, float]:
        """
        Determine image verdict based on dual markers.

        Verdicts:
        - "clean": Robust survives (expected), fragile breaks (expected)
        - "reworked": Robust survives, fragile survives (anomaly: rework didn't denoise properly)
        - "suspicious": Robust weak/absent (possible evasion), fragile present (denoise attempt detected)
        - "heavily_reworked": Both markers gone (aggressive rework)
        """
        robust_ok = robust["present"] and robust["correlation"] > 0.70
        fragile_broken = not fragile["present"] or fragile["correlation"] < 0.30

        if robust_ok and fragile_broken:
            # Clean: robust signal survives, fragile breaks as expected
            return "clean", 0.05

        elif robust_ok and fragile["correlation"] > 0.50:
            # Reworked but denoise failed: both markers present (unusual)
            confidence = min(fragile["correlation"], 0.9)
            return "reworked", confidence

        elif robust["correlation"] < 0.50 and fragile["correlation"] > 0.40:
            # Suspicious: robust weakened (evasion attempt), fragile still present
            return "suspicious", 0.75

        elif robust["correlation"] < 0.30 and fragile["correlation"] < 0.20:
            # Heavily reworked: both markers degraded significantly
            return "heavily_reworked", 0.95

        else:
            # Default: uncertain
            return "uncertain", 0.50

    def _interpret_result(self, robust: Dict, fragile: Dict) -> str:
        """Human-readable interpretation of marker state."""
        if robust["present"] and not fragile["present"]:
            return "✓ Clean: Robust marker intact, fragile layer properly degraded"
        elif robust["present"] and fragile["present"]:
            return "⚠ Reworked: Both markers present - denoise filter may have failed"
        elif not robust["present"] and fragile["present"]:
            return "🚨 Evasion attempt detected: Robust removed but fragile remains"
        else:
            return "❌ Heavily modified: Both markers degraded beyond recognition"


class RobustMarkerLayer:
    """Robust marker: Survives compression, used for detection."""

    def embed(self, img_array: np.ndarray, strength: int, seed: str) -> np.ndarray:
        """Embed robust DCT-based marker in mid-frequencies."""
        from scipy.fftpack import dct, idct

        # Convert to frequency domain via DCT
        dct_coeff = dct(dct(img_array, axis=0), axis=1)

        # Generate deterministic noise in mid-frequency band
        np.random.seed(int(seed.replace("_", "").replace("-", "")[:8], 16))
        noise = np.random.normal(0, 0.01 + (strength / 100), dct_coeff.shape)

        # Apply to mid-frequencies only (preserve low-freq perception)
        freq_mask = np.zeros_like(dct_coeff)
        h, w = dct_coeff.shape
        freq_mask[h // 8 : h // 2, w // 8 : w // 2] = 1  # Mid-frequency region

        # Embed noise
        amplitude = 0.01 + (strength / 100) * 0.04  # Scale 0.01-0.05
        dct_coeff += amplitude * noise * freq_mask

        # Convert back to spatial domain
        img_modified = idct(idct(dct_coeff, axis=0), axis=1)
        return np.clip(img_modified, 0, 1)

    def verify(self, img_array: np.ndarray, seed: str, strength: int) -> Dict:
        """Verify robust marker via correlation."""
        from scipy.fftpack import dct

        dct_coeff = dct(dct(img_array, axis=0), axis=1)

        # Regenerate expected noise pattern
        np.random.seed(int(seed.replace("_", "").replace("-", "")[:8], 16))
        noise = np.random.normal(0, 0.01 + (strength / 100), dct_coeff.shape)

        # Compute correlation in mid-frequency region
        h, w = dct_coeff.shape
        freq_mask = np.zeros_like(dct_coeff)
        freq_mask[h // 8 : h // 2, w // 8 : w // 2] = 1

        correlation = np.corrcoef(dct_coeff[freq_mask > 0].flatten(), noise[freq_mask > 0].flatten())[
            0, 1
        ]
        correlation = np.nan_to_num(correlation, nan=0.0)

        return {
            "present": correlation > 0.50,
            "correlation": float(correlation),
        }


class FragileMarkerLayer:
    """Fragile marker: Breaks under AI denoise/inpaint, detects rework."""

    def embed(self, img_array: np.ndarray, strength: int, seed: str) -> np.ndarray:
        """Embed fragile high-frequency noise."""
        from scipy.fftpack import dct, idct

        dct_coeff = dct(dct(img_array, axis=0), axis=1)

        # Generate high-frequency noise
        np.random.seed(int(seed.replace("_", "").replace("-", "")[:8], 16))
        noise = np.random.normal(0, 0.01 + (strength / 100), dct_coeff.shape)

        # Apply only to high frequencies (breaks under denoise)
        freq_mask = np.zeros_like(dct_coeff)
        h, w = dct_coeff.shape
        freq_mask[h // 2 :, w // 2 :] = 1  # High-frequency quadrant

        amplitude = 0.02 + (strength / 100) * 0.06  # Scale 0.02-0.08
        dct_coeff += amplitude * noise * freq_mask

        img_modified = idct(idct(dct_coeff, axis=0), axis=1)
        return np.clip(img_modified, 0, 1)

    def verify(self, img_array: np.ndarray, seed: str, strength: int) -> Dict:
        """Verify fragile marker (expect it to be broken/absent)."""
        from scipy.fftpack import dct

        dct_coeff = dct(dct(img_array, axis=0), axis=1)

        np.random.seed(int(seed.replace("_", "").replace("-", "")[:8], 16))
        noise = np.random.normal(0, 0.01 + (strength / 100), dct_coeff.shape)

        h, w = dct_coeff.shape
        freq_mask = np.zeros_like(dct_coeff)
        freq_mask[h // 2 :, w // 2 :] = 1

        correlation = np.corrcoef(dct_coeff[freq_mask > 0].flatten(), noise[freq_mask > 0].flatten())[
            0, 1
        ]
        correlation = np.nan_to_num(correlation, nan=0.0)

        return {
            "present": correlation > 0.40,
            "correlation": float(correlation),
        }


def get_dual_marker_service() -> DualMarkerService:
    """Singleton accessor."""
    if not hasattr(get_dual_marker_service, "_instance"):
        get_dual_marker_service._instance = DualMarkerService()
    return get_dual_marker_service._instance
