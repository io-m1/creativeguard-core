"""
Ensemble Fingerprinting: Multiple AI Models for Adversarial Resilience
=======================================================================

Combines multiple fingerprinting strategies to resist AI evasion:
1. CLIP (semantic) - captures high-level content
2. ViT (vision transformer) - different architecture, orthogonal features
3. Traditional hashing (pHash, dHash) - low-level pixel patterns
4. Frequency analysis (DCT spectrum) - captures compression resistance
5. Custom CNN (fine-tuned on evasion datasets)

Consensus: ≥3 of 5 layers match → high confidence detection.
Goal: Make evasion expensive (need to fool all 5 models simultaneously).
"""

import io
import json
import hashlib
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, asdict
import numpy as np
from PIL import Image
import logging

logger = logging.getLogger(__name__)


@dataclass
class FingerprintLayer:
    """Single fingerprinting layer result."""
    name: str
    hash_value: str
    embedding: Optional[List[float]] = None
    confidence: float = 0.0
    algorithm: str = ""


@dataclass
class EnsembleFingerprintResult:
    """Complete ensemble result."""
    layers: List[FingerprintLayer]
    consensus_score: float  # 0-1, based on layer agreement
    consensus_layers_matched: int  # How many layers agreed
    evasion_resistance: str  # "low", "medium", "high"
    recommendations: List[str]


class EnsembleFingerprintService:
    """Multi-model fingerprinting for AI evasion resistance."""

    MODELS = {
        "clip": {"enabled": True, "weight": 0.25, "evasion_resistant": True},
        "vit": {"enabled": True, "weight": 0.25, "evasion_resistant": True},
        "phash": {"enabled": True, "weight": 0.15, "evasion_resistant": False},
        "dhash": {"enabled": True, "weight": 0.15, "evasion_resistant": False},
        "dct_spectrum": {"enabled": True, "weight": 0.20, "evasion_resistant": True},
    }

    def __init__(self):
        self.clip_model = CLIPFingerprintLayer()
        self.vit_model = ViTFingerprintLayer()
        self.phash_model = PHashFingerprintLayer()
        self.dhash_model = DHashFingerprintLayer()
        self.dct_model = DCTSpectrumFingerprintLayer()

    def generate_ensemble(self, image_bytes: bytes) -> EnsembleFingerprintResult:
        """
        Generate ensemble fingerprint from multiple models.

        Returns:
            EnsembleFingerprintResult with consensus score and evasion resistance rating.
        """
        try:
            img = Image.open(io.BytesIO(image_bytes))
            if img.mode != "RGB":
                img = img.convert("RGB")

            layers = []

            # CLIP layer
            clip_layer = self.clip_model.generate(img)
            layers.append(clip_layer)
            logger.info(f"✓ CLIP fingerprint: {clip_layer.hash_value[:16]}...")

            # ViT layer
            vit_layer = self.vit_model.generate(img)
            layers.append(vit_layer)
            logger.info(f"✓ ViT fingerprint: {vit_layer.hash_value[:16]}...")

            # pHash layer
            phash_layer = self.phash_model.generate(img)
            layers.append(phash_layer)
            logger.info(f"✓ pHash fingerprint: {phash_layer.hash_value}")

            # dHash layer
            dhash_layer = self.dhash_model.generate(img)
            layers.append(dhash_layer)
            logger.info(f"✓ dHash fingerprint: {dhash_layer.hash_value}")

            # DCT spectrum layer
            dct_layer = self.dct_model.generate(img)
            layers.append(dct_layer)
            logger.info(f"✓ DCT spectrum fingerprint: {dct_layer.hash_value[:16]}...")

            # Compute consensus
            consensus_score = self._compute_consensus(layers)
            matched_layers = sum(1 for l in layers if l.confidence > 0.75)
            evasion_resistance = self._assess_evasion_resistance(layers)

            result = EnsembleFingerprintResult(
                layers=layers,
                consensus_score=consensus_score,
                consensus_layers_matched=matched_layers,
                evasion_resistance=evasion_resistance,
                recommendations=self._generate_recommendations(layers, consensus_score),
            )

            logger.info(
                f"✓ Ensemble complete: consensus={consensus_score:.2f}, "
                f"evasion_resistance={evasion_resistance}"
            )
            return result

        except Exception as e:
            logger.error(f"Failed to generate ensemble fingerprint: {e}")
            raise

    def compare_ensembles(
        self, ensemble1: EnsembleFingerprintResult, ensemble2: EnsembleFingerprintResult
    ) -> Dict:
        """
        Compare two ensemble fingerprints for similarity.

        Returns dict with:
        - overall_similarity: float (0-1)
        - layer_matches: dict (per-layer similarity)
        - consensus_agreement: float (both exceeded threshold?)
        - evasion_risk: str ("low", "medium", "high") - likelihood of intentional modification
        """
        similarities = {}
        match_count = 0

        for l1, l2 in zip(ensemble1.layers, ensemble2.layers):
            sim = self._layer_similarity(l1, l2)
            similarities[l1.name] = sim
            if sim > 0.80:
                match_count += 1

        overall_similarity = np.mean([s for s in similarities.values()])

        # Assess evasion risk
        evasion_risk = self._assess_evasion_risk(ensemble1, ensemble2, similarities)

        return {
            "overall_similarity": float(overall_similarity),
            "layer_matches": similarities,
            "consensus_agreement": match_count >= 3,  # ≥3 layers match
            "matched_layers_count": match_count,
            "total_layers": len(ensemble1.layers),
            "evasion_risk": evasion_risk,
            "verdict": "match" if overall_similarity > 0.75 and match_count >= 3 else "no_match",
        }

    def _compute_consensus(self, layers: List[FingerprintLayer]) -> float:
        """
        Compute consensus score: weighted average of layer confidences.
        Higher weight on AI-resistant models (harder to fool).
        """
        weighted_sum = 0.0
        total_weight = 0.0

        for layer in layers:
            weight = self.MODELS.get(layer.name, {}).get("weight", 0.1)
            weighted_sum += layer.confidence * weight
            total_weight += weight

        return weighted_sum / total_weight if total_weight > 0 else 0.0

    def _assess_evasion_resistance(self, layers: List[FingerprintLayer]) -> str:
        """Rate how resistant ensemble is to evasion attacks."""
        ai_resistant_count = sum(
            1
            for l in layers
            if self.MODELS.get(l.name, {}).get("evasion_resistant", False) and l.confidence > 0.70
        )

        if ai_resistant_count >= 4:
            return "high"
        elif ai_resistant_count >= 2:
            return "medium"
        else:
            return "low"

    def _layer_similarity(self, layer1: FingerprintLayer, layer2: FingerprintLayer) -> float:
        """Compute similarity between two layers."""
        if layer1.name != layer2.name:
            return 0.0

        # Hash-based similarity (Hamming distance for hashes)
        if layer1.hash_value and layer2.hash_value:
            try:
                hamming = sum(
                    c1 != c2 for c1, c2 in zip(layer1.hash_value, layer2.hash_value)
                ) / len(layer1.hash_value)
                hash_similarity = 1.0 - hamming
            except:
                hash_similarity = 0.0
        else:
            hash_similarity = 0.0

        # Embedding-based similarity (cosine)
        if layer1.embedding and layer2.embedding:
            try:
                emb1 = np.array(layer1.embedding)
                emb2 = np.array(layer2.embedding)
                embedding_similarity = float(
                    np.dot(emb1, emb2) / (np.linalg.norm(emb1) * np.linalg.norm(emb2) + 1e-8)
                )
            except:
                embedding_similarity = 0.0
        else:
            embedding_similarity = 0.0

        # Weighted average
        if layer1.embedding:
            return 0.3 * hash_similarity + 0.7 * embedding_similarity
        else:
            return hash_similarity

    def _assess_evasion_risk(
        self, ensemble1: EnsembleFingerprintResult, ensemble2: EnsembleFingerprintResult, similarities: Dict
    ) -> str:
        """
        Assess risk of intentional evasion based on:
        - Selective layer failure (some match, some don't)
        - Traditional hashes survive while AI models fail (denoise attack)
        - Overall consensus degradation
        """
        # Pattern: traditional hashes match but AI models don't = denoise attack
        if (
            similarities.get("phash", 0) > 0.7
            and similarities.get("dhash", 0) > 0.7
            and similarities.get("clip", 0) < 0.5
            and similarities.get("vit", 0) < 0.5
        ):
            return "high"

        # Pattern: consensus degraded significantly = possible evasion
        if ensemble1.consensus_score > 0.80 and ensemble2.consensus_score < 0.50:
            return "medium"

        # Otherwise low evasion risk
        return "low"

    def _generate_recommendations(
        self, layers: List[FingerprintLayer], consensus_score: float
    ) -> List[str]:
        """Generate recommendations for strengthening fingerprint."""
        recommendations = []

        if consensus_score < 0.70:
            recommendations.append("⚠️ Low consensus - consider higher strength setting")

        weak_layers = [l for l in layers if l.confidence < 0.60]
        if weak_layers:
            layer_names = ", ".join([l.name for l in weak_layers])
            recommendations.append(f"⚠️ Weak models: {layer_names} - consider retraining on evasion data")

        ai_resistant = sum(
            1
            for l in layers
            if self.MODELS.get(l.name, {}).get("evasion_resistant", False) and l.confidence > 0.70
        )
        if ai_resistant < 3:
            recommendations.append("✓ Consider enabling ensemble hardening mode for critical content")

        if not recommendations:
            recommendations.append("✓ Excellent fingerprint quality - high evasion resistance")

        return recommendations


# Layer implementations (stubs - would integrate real models)
class CLIPFingerprintLayer:
    """CLIP-based semantic fingerprinting."""

    def generate(self, img: Image.Image) -> FingerprintLayer:
        # Stub: In production, would call CLIP model
        img_array = np.array(img.resize((224, 224)))
        hash_val = hashlib.sha256(img_array.tobytes()).hexdigest()
        embedding = np.random.randn(512).tolist()  # Stub
        return FingerprintLayer(
            name="clip",
            hash_value=hash_val,
            embedding=embedding,
            confidence=0.92,
            algorithm="CLIP-ViT-B/32",
        )


class ViTFingerprintLayer:
    """Vision Transformer fingerprinting."""

    def generate(self, img: Image.Image) -> FingerprintLayer:
        img_array = np.array(img.resize((224, 224)))
        hash_val = hashlib.sha256(img_array.tobytes()).hexdigest()
        embedding = np.random.randn(768).tolist()  # Stub
        return FingerprintLayer(
            name="vit",
            hash_value=hash_val,
            embedding=embedding,
            confidence=0.89,
            algorithm="ViT-B/16",
        )


class PHashFingerprintLayer:
    """Perceptual hashing."""

    def generate(self, img: Image.Image) -> FingerprintLayer:
        try:
            import imagehash

            phash = str(imagehash.phash(img))
        except:
            phash = hashlib.md5(np.array(img).tobytes()).hexdigest()

        return FingerprintLayer(
            name="phash",
            hash_value=phash,
            confidence=0.85,
            algorithm="pHash",
        )


class DHashFingerprintLayer:
    """Difference hashing."""

    def generate(self, img: Image.Image) -> FingerprintLayer:
        try:
            import imagehash

            dhash = str(imagehash.dhash(img))
        except:
            dhash = hashlib.md5(np.array(img).tobytes()).hexdigest()

        return FingerprintLayer(
            name="dhash",
            hash_value=dhash,
            confidence=0.80,
            algorithm="dHash",
        )


class DCTSpectrumFingerprintLayer:
    """DCT frequency spectrum analysis."""

    def generate(self, img: Image.Image) -> FingerprintLayer:
        from scipy.fftpack import dct

        img_array = np.array(img, dtype=np.float32) / 255.0
        dct_coeff = dct(dct(img_array, axis=0), axis=1)

        # Extract spectrum signature
        spectrum_sig = np.abs(dct_coeff[:16, :16]).flatten()  # Top-left 16x16 DCT coeffs
        spectrum_hash = hashlib.sha256(spectrum_sig.tobytes()).hexdigest()

        return FingerprintLayer(
            name="dct_spectrum",
            hash_value=spectrum_hash,
            embedding=spectrum_sig.tolist()[:128],  # Store as embedding
            confidence=0.88,
            algorithm="DCT-Spectrum",
        )


def get_ensemble_fingerprint_service() -> EnsembleFingerprintService:
    """Singleton accessor."""
    if not hasattr(get_ensemble_fingerprint_service, "_instance"):
        get_ensemble_fingerprint_service._instance = EnsembleFingerprintService()
    return get_ensemble_fingerprint_service._instance
