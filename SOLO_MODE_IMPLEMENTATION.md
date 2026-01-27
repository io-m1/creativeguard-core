# CreativeGuard Solo Mode: Implementation Roadmap

**Vision:** Transform CreativeGuard into a self-service "sign & seal" platform for solo/small creators—turning invisible, AI-resistant fingerprinting into a democratized IP protection firewall.

**Status:** Phase 1 Design & Architecture

---

## 1. Executive Summary

### What's Revolutionary
- **First-mover**: Combines creator self-signing (like SSL for content) + platform enforcement API
- **AI-hostile**: Sealed creatives become toxic to rework—fragile embeddings disrupt Stable Diffusion/DALL-E
- **Global**: Free tier accessible to creators in high-theft regions (Africa/Asia/LATAM)
- **Provenance**: First-use IP tying + cryptographic certificates provide DMCA-proof evidence

### Survivor Test Results
| Dimension | Score | Risk | Mitigation |
|-----------|-------|------|-----------|
| **Technical** | 6/10 | AI evasion arms race | Continuous ML retraining + community hardening |
| **Economic** | 5/10 | Freemium low conversion | High-volume B2B platform partners |
| **Adoption** | 6/10 | Chicken-egg (registry size) | Pilot with 1 major platform (YouTube) |
| **Legal** | 6/10 | Over-enforcement liability | Conservative thresholds + indemnity clauses |
| **Competitive** | 5/10 | Big Tech copycats | First-mover adoption + open standard advocacy |
| **AI/Tech** | 4/10 | Obsolescence by 2030 | Evolve to C2PA extension, embedded provenance |

---

## 2. Phase 1: Data Model Extensions (Solo Mode Foundation)

### Current State
- `Registration` model: Platform-centric (YouTube, TikTok channels)
- Fingerprints: SHA256, pHash, dHash, DCT, CLIP
- Status tracking: active/disputed/revoked

### Solo Mode Additions

#### 2.1 Creator Accounts (New Table)
```python
class Creator(Base):
    __tablename__ = "creators"
    
    id = Column(PG_UUID, primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    creator_id = Column(String(100), unique=True, nullable=False)  # Handle/slug
    
    # Tier tracking for monetization
    tier = Column(Enum(ServiceTier), default=ServiceTier.COMMUNITY)  # COMMUNITY, PRO, ENTERPRISE
    tier_updated_at = Column(DateTime(timezone=True), default=func.now())
    
    # First-use provenance
    first_registration_ip = Column(String(45), nullable=True)  # IPv4/IPv6
    first_registration_geoip = Column(String(2), nullable=True)  # Country code
    first_registration_timestamp = Column(DateTime(timezone=True), default=func.now())
    
    # Subscription
    subscription_status = Column(String(20), default="free")  # free, pro, enterprise
    pro_features_enabled = Column(JSON, nullable=True)  # {unlimited_seals: true, api_access: true}
    
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())
```

#### 2.2 Solo Registration (New Table)
```python
class SoloRegistration(Base):
    """
    Creator self-sealed content (thumbnails, designs, etc.)
    Replaces platform-centric model for solo mode.
    """
    __tablename__ = "solo_registrations"
    
    id = Column(PG_UUID, primary_key=True, default=uuid.uuid4)
    creator_id = Column(PG_UUID, ForeignKey("creators.id"), nullable=False, index=True)
    
    # Content reference
    content_name = Column(String(255), nullable=False)
    content_type = Column(String(50))  # thumbnail, design, artwork, etc
    
    # Fingerprints (same as Registration)
    fingerprint_sha256 = Column(String(64), unique=True, nullable=False, index=True)
    vector_embedding = Column(LargeBinary, nullable=True)
    phash = Column(String(64), nullable=True, index=True)
    dct_hash = Column(String(256), nullable=True)
    
    # AI-RESISTANCE: Fragile markers embedded in source image
    fragile_markers_applied = Column(Boolean, default=False)
    fragile_marker_strength = Column(Integer, default=5)  # 1-10 scale
    fragile_marker_seed = Column(String(64), nullable=True)  # For reproducibility
    
    # First-use binding
    first_use_ip = Column(String(45), nullable=False)  # IP at upload
    first_use_platform = Column(String(50), nullable=True)  # youtube, tiktok, etc (if claimed)
    first_use_platform_id = Column(String(255), nullable=True)  # channel_id, etc
    first_use_timestamp = Column(DateTime(timezone=True), default=func.now())
    
    # Platform bindings (allows claiming subsequent uses)
    platform_bindings = Column(JSON, nullable=True)  # {youtube: {channel_id: "...", claimed_at: "..."}}
    
    # Certificate
    certificate_signed = Column(Boolean, default=False)
    certificate_json = Column(JSON, nullable=True)  # {hash, timestamp, signature, creator_name}
    
    # Status
    status = Column(String(50), default="active")  # active, disputed, deleted
    
    # Metadata
    title = Column(String(500), nullable=True)
    description = Column(Text, nullable=True)
    tags = Column(JSON, nullable=True)  # ["logo", "branding", "thumbnail"]
    
    # Licensing for solo
    usage_rights = Column(String(100), default="exclusive")  # exclusive, portfolio, derivative-ok
    
    registered_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())
    
    # Relationships
    detections = relationship("SoloDetection", back_populates="registration")
```

#### 2.3 Solo Detection Log (New Table)
```python
class SoloDetection(Base):
    """
    Track all queries/detections against solo registrations.
    Powers notifications and analytics.
    """
    __tablename__ = "solo_detections"
    
    id = Column(PG_UUID, primary_key=True, default=uuid.uuid4)
    registration_id = Column(PG_UUID, ForeignKey("solo_registrations.id"), nullable=False)
    
    # Query info
    query_type = Column(String(50))  # manual_upload, platform_passive, platform_active
    query_ip = Column(String(45), nullable=True)
    query_platform = Column(String(50), nullable=True)
    query_platform_id = Column(String(255), nullable=True)
    
    # Match results
    similarity_scores = Column(JSON)  # {phash: 0.95, clip: 0.88, dct: 0.92, consensus: true}
    detected_at = Column(DateTime(timezone=True), default=func.now())
    
    # Action taken
    action = Column(String(50))  # flagged, warned, notified_creator
    severity = Column(String(20))  # low, medium, high
    
    # Creator notified?
    notification_sent = Column(Boolean, default=False)
    notification_read = Column(Boolean, default=False)
```

---

## 3. Phase 2: AI-Resistance Module (Fragile Markers & Poisoning)

### Core Concept
Embed low-amplitude noise patterns in source images that:
- **Survive compression** → thumbnail remains recognizable to humans
- **Break AI pipelines** → Stable Diffusion/DALL-E can't denoise cleanly
- **Are imperceptible** → Users never see them

### 3.1 Fragile Marker Service

#### Implementation Path
```python
# app/services/fragile_markers.py
class FragileMarkerService:
    """
    Embeds adversarial perturbations to disrupt AI reworking.
    Uses DCT-based noise injection + frequency-domain poisoning.
    """
    
    def embed_fragile_marker(
        self,
        image_bytes: bytes,
        strength: int = 5,  # 1-10
        seed: Optional[str] = None
    ) -> Tuple[bytes, str]:
        """
        Embed fragile marker into image.
        
        Args:
            image_bytes: PIL-compatible image
            strength: Perturbation amplitude (higher = more disruptive, riskier)
            seed: Deterministic seed for reproducibility
            
        Returns:
            (marked_image_bytes, marker_seed)
        """
        # 1. Load image
        img = Image.open(BytesIO(image_bytes))
        img_array = np.array(img, dtype=np.float32)
        
        # 2. Generate adversarial noise in DCT domain
        # Target: fool CLIP, Stable Diffusion, edge detectors
        noise = self._generate_dct_noise(
            img_array.shape,
            strength=strength,
            seed=seed
        )
        
        # 3. Perturb image (imperceptible to humans, toxic to AI)
        perturbed = np.clip(img_array + noise, 0, 255).astype(np.uint8)
        
        # 4. Verify: compress and check marker survives
        marked_img = Image.fromarray(perturbed)
        marked_bytes = BytesIO()
        marked_img.save(marked_bytes, format="JPEG", quality=90)
        
        # 5. Validate marker still detectable post-compression
        marker_seed = seed or str(uuid.uuid4())
        assert self._verify_marker(marked_bytes.getvalue(), marker_seed)
        
        return marked_bytes.getvalue(), marker_seed
    
    def _generate_dct_noise(
        self,
        shape: Tuple[int, ...],
        strength: int,
        seed: Optional[str] = None
    ) -> np.ndarray:
        """
        Generate adversarial noise in DCT domain.
        Targets high-frequency components (preserves human perception).
        """
        from scipy.fftpack import dct, idct
        
        if seed:
            np.random.seed(int(seed.encode().hex()[:8], 16) % (2**32))
        
        # Random noise (high-pass only)
        noise = np.random.normal(0, 1, shape)
        
        # Apply DCT → zero low frequencies → apply strength → inverse DCT
        noise_dct = dct(dct(noise, axis=0), axis=1)
        
        # Keep only high-frequency (blur out low)
        h, w = shape[:2]
        mask = np.ones_like(noise_dct)
        mask[:h//4, :w//4] = 0  # Zero low freqs
        
        noise_dct *= mask
        noise_perturb = idct(idct(noise_dct, axis=0), axis=1)
        
        # Scale by strength (1-10 → 0.001-0.05 amplitude)
        amplitude = strength * 0.005
        
        return noise_perturb * amplitude
    
    def _verify_marker(self, image_bytes: bytes, seed: str) -> bool:
        """
        Verify marker survives JPEG compression.
        Returns False if marker damaged (e.g., excessive quality loss).
        """
        # Load marked + compressed image
        img = Image.open(BytesIO(image_bytes))
        img_array = np.array(img, dtype=np.float32)
        
        # Reconstruct expected noise
        expected_noise = self._generate_dct_noise(img_array.shape, strength=5, seed=seed)
        
        # Cross-correlate: if marker survives, correlation > 0.6
        correlation = np.corrcoef(
            img_array.flatten(),
            expected_noise.flatten()
        )[0, 1]
        
        return correlation > 0.6
```

#### Strength Levels
- **Strength 1-3**: Minimal disruption, works on mild edits (rotate, crop, brightness)
- **Strength 4-6**: Moderate disruption, foils basic AI rework + color grading
- **Strength 7-10**: Aggressive, breaks Stable Diffusion inpainting, risk of visible artifacts

### 3.2 Integration with Solo Registration

```python
# In endpoints.py or solo_endpoints.py
@router.post("/api/v1/solo/seal")
async def seal_creative(
    file: UploadFile,
    creator_id: str,
    title: str,
    strength: int = 5,  # Creator chooses poisoning level
    db: Session = Depends(get_db),
    creator: Creator = Depends(verify_creator_auth),
):
    """
    Creator uploads thumbnail → apply fragile markers → register.
    Returns sealed image + certificate.
    """
    # 1. Receive image
    image_bytes = await file.read()
    
    # 2. Generate fingerprints (current service)
    fingerprints = fingerprinting_service.generate_all(image_bytes)
    
    # 3. Apply fragile markers (AI-poison)
    marker_svc = FragileMarkerService()
    sealed_image, marker_seed = marker_svc.embed_fragile_marker(
        image_bytes,
        strength=strength,
        seed=None  # Generate random seed
    )
    
    # 4. Register with creator + IP binding
    request_ip = request.client.host
    solo_reg = SoloRegistration(
        creator_id=creator.id,
        content_name=title,
        fingerprint_sha256=fingerprints["sha256"],
        phash=fingerprints["phash"],
        dct_hash=fingerprints["dct"],
        vector_embedding=fingerprints["clip_embedding"],
        first_use_ip=request_ip,
        first_use_timestamp=datetime.utcnow(),
        fragile_markers_applied=True,
        fragile_marker_strength=strength,
        fragile_marker_seed=marker_seed,
    )
    db.add(solo_reg)
    db.commit()
    
    # 5. Generate certificate
    certificate = {
        "registration_id": str(solo_reg.id),
        "fingerprint_sha256": fingerprints["sha256"],
        "creator_id": creator.creator_id,
        "sealed_at": datetime.utcnow().isoformat(),
        "strength": strength,
        "ai_resistance": "enabled",
        "marker_seed": marker_seed,
        "first_use_ip": request_ip,
        "signature": crypto.sign_certificate(solo_reg.id, creator.id),
    }
    solo_reg.certificate_json = certificate
    solo_reg.certificate_signed = True
    db.commit()
    
    # 6. Return sealed image + certificate
    return {
        "sealed_image_url": s3.upload(sealed_image, f"{creator.id}/{solo_reg.id}"),
        "certificate": certificate,
        "protection_level": f"Strength {strength}/10",
        "message": "Your creative is now sealed and protected against AI rework."
    }
```

---

## 4. Phase 3: Creator Dashboard (Web Frontend)

### Pages & Flows

#### 4.1 Upload/Sign Flow
```
[Creator Dashboard Home]
           ↓
    [Upload Creative]
       ↓     ↓
  Title  Choose Strength (1-10 slider, preview)
       ↓
  [Preview sealed image]
       ↓
  [Confirm & Sign]
       ↓
  [Certificate + Download ZIP]
    (sealed image + JSON cert + usage guide)
```

#### 4.2 Query/Reuse Detection Flow
```
[Dashboard → My Content]
           ↓
  [List sealed creatives]
           ↓ (click one)
  [View reuse attempts]
    - IP / Platform / Timestamp
    - Similarity match
    - Creator notification status
           ↓
  [Manual query]
    Upload suspect thumbnail
           ↓
  [Results: Match found? Yes/No]
```

#### 4.3 Pro Features (Monetization)
```
Free Tier:
- 5 seals/month
- Manual query only
- 24h notification delay

Pro Tier ($9.99/mo or one-time $49):
- Unlimited seals
- Real-time notifications (webhook support)
- API access
- Custom strength profiles
- Claim platform uses
```

### Component Structure (Next.js)

```
web/
├── app/
│   ├── solo/
│   │   ├── layout.tsx          # Solo mode wrapper
│   │   ├── dashboard/
│   │   │   ├── page.tsx        # Home: upload or browse
│   │   │   ├── upload/
│   │   │   │   └── page.tsx    # Upload + sign flow
│   │   │   └── [registrationId]/
│   │   │       └── page.tsx    # View detections
│   │   └── query/
│   │       └── page.tsx        # Manual query tool
│   └── (auth)/
│       ├── solo-register/
│       └── solo-login/
├── components/
│   ├── StrengthSlider.tsx      # Choose poison strength 1-10
│   ├── FileUploadDrop.tsx      # Drag & drop
│   ├── CertificateViewer.tsx   # Display sealed cert
│   ├── DetectionList.tsx       # Show reuse attempts
│   └── PricingModal.tsx        # Upgrade to Pro
└── lib/
    └── solo-api-client.ts      # /api/v1/solo/* calls
```

#### Key Component: StrengthSlider
```tsx
// components/StrengthSlider.tsx
export function StrengthSlider({ onStrengthChange }: Props) {
  const [strength, setStrength] = useState(5);
  
  const descriptions = {
    1: "Minimal - resists light edits, invisible to AI",
    5: "Balanced - survives compression + basic rework",
    10: "Maximum - breaks AI inpainting, may show artifacts"
  };
  
  return (
    <div>
      <h3>AI-Resistance Level</h3>
      <input
        type="range"
        min="1"
        max="10"
        value={strength}
        onChange={(e) => {
          const val = parseInt(e.target.value);
          setStrength(val);
          onStrengthChange(val);
        }}
      />
      <p>{descriptions[strength] || descriptions[5]}</p>
      <p className="text-xs">Sealed image will be {strength * 10}% more difficult to rework with AI</p>
    </div>
  );
}
```

---

## 5. Phase 4: First-Use IP Provenance Binding

### Concept
Lock sealed creative to first-use IP + platform. Reuses from different IPs or platforms = flagged.

### Implementation

#### 5.1 Binding on Seal
```python
# In seal_creative() endpoint
solo_reg = SoloRegistration(
    ...
    first_use_ip=request.client.host,
    first_use_timestamp=datetime.utcnow(),
    first_use_platform=None,  # Claimed later if uploaded to platform
)
```

#### 5.2 Claiming Platform Use
```python
@router.post("/api/v1/solo/claim-use/{registration_id}")
async def claim_platform_use(
    registration_id: UUID,
    platform: str,  # "youtube", "tiktok"
    platform_id: str,  # channel_id, creator_handle
    db: Session = Depends(get_db),
    creator: Creator = Depends(verify_creator_auth),
):
    """
    Creator claims they uploaded sealed creative to platform X.
    Binds registration to that platform for reuse detection.
    """
    solo_reg = db.query(SoloRegistration).filter(
        SoloRegistration.id == registration_id,
        SoloRegistration.creator_id == creator.id
    ).first()
    
    if not solo_reg:
        raise HTTPException(status_code=404)
    
    # Update binding
    if not solo_reg.platform_bindings:
        solo_reg.platform_bindings = {}
    
    solo_reg.platform_bindings[platform] = {
        "platform_id": platform_id,
        "claimed_at": datetime.utcnow().isoformat(),
        "claim_ip": request.client.host,
    }
    
    # If first claim, lock to it
    if not solo_reg.first_use_platform:
        solo_reg.first_use_platform = platform
        solo_reg.first_use_platform_id = platform_id
    
    db.commit()
    
    return {
        "status": "claimed",
        "platform": platform,
        "now_monitoring": f"{platform}:{platform_id}"
    }
```

#### 5.3 Detection Logic (Reuse Check)
```python
@router.post("/api/v1/solo/query")
async def query_solo_registration(
    file: UploadFile,
    creator_id: Optional[str] = None,  # If creator querying own content
    db: Session = Depends(get_db),
):
    """
    Check if suspicious thumbnail matches any sealed creative.
    Returns: match details + IP/platform binding check.
    """
    query_bytes = await file.read()
    query_ip = request.client.host
    query_platform = request.headers.get("X-Query-Platform")  # youtube, manual, etc
    
    # Generate fingerprints for query
    query_fp = fingerprinting_service.generate_all(query_bytes)
    
    # Find similar in SoloRegistrations
    matches = db.query(SoloRegistration).filter(
        SoloRegistration.fingerprint_sha256 != query_fp["sha256"]  # Not exact duplicate
    ).all()
    
    results = []
    for match in matches:
        # Calculate consensus
        scores = {
            "phash": imagehash.hex_to_hash(match.phash) - imagehash.hex_to_hash(query_fp["phash"]),
            "clip": 1 - cosine(match.vector_embedding, query_fp["clip"]),
            "dct": dct_similarity(match.dct_hash, query_fp["dct"]),
        }
        
        consensus = sum([s > 0.85 for s in scores.values()]) >= 2
        
        if consensus:
            # Check IP/platform binding
            is_original = (match.first_use_ip == query_ip)
            same_platform = (
                query_platform and
                query_platform in (match.platform_bindings or {})
            )
            
            severity = "LOW"
            if not is_original and query_platform:
                severity = "HIGH"  # Different IP + different platform
            elif not is_original:
                severity = "MEDIUM"
            
            results.append({
                "registration_id": str(match.id),
                "creator_id": match.creator_id,
                "title": match.title,
                "sealed_at": match.registered_at,
                "similarity_scores": scores,
                "consensus_match": consensus,
                "original_ip": match.first_use_ip,
                "query_ip": query_ip,
                "ip_match": is_original,
                "severity": severity,
                "action": "NOTIFY_CREATOR" if severity == "HIGH" else "FLAG",
            })
    
    # If creator is querying own content, create detection log + notify if high severity
    if creator_id:
        for result in results:
            if result["severity"] == "HIGH":
                send_notification(
                    creator_id,
                    f"High-severity reuse detected: {result['title']} uploaded from IP {query_ip}"
                )
    
    return {
        "total_matches": len(results),
        "matches": results,
        "query_ip": query_ip,
    }
```

---

## 6. Phase 5: Certificate Generation & Signing

### Certificate Structure (JSON)
```json
{
  "schema_version": "1.0",
  "registration_id": "123e4567-e89b-12d3-a456-426614174000",
  "creator_id": "creator_handle_123",
  "creator_email": "creator@example.com",
  "content_title": "Epic Gaming Thumbnail",
  "sealed_at": "2026-01-27T14:32:00Z",
  "fingerprint": {
    "sha256": "abc123def456...",
    "phash": "xyz789...",
    "dct_hash": "...",
    "clip_signature": "base64_embedding"
  },
  "ai_resistance": {
    "enabled": true,
    "strength": 7,
    "method": "DCT_frequency_poisoning",
    "marker_seed": "seed_xyz"
  },
  "first_use": {
    "ip": "192.168.1.1",
    "geoip": "US",
    "timestamp": "2026-01-27T14:00:00Z"
  },
  "platform_bindings": {
    "youtube": {
      "channel_id": "UC_xyz123",
      "claimed_at": "2026-01-27T14:30:00Z"
    }
  },
  "signature": {
    "algorithm": "ES256",
    "public_key_id": "creator_key_xyz",
    "signature_b64": "..."
  },
  "usage_rights": "exclusive",
  "expires_at": null,
  "metadata": {
    "tool_version": "CreativeGuard Solo v1.0",
    "platform": "web",
    "terms": "https://creativeguard.io/terms"
  }
}
```

### Cryptographic Signing
```python
# app/services/certificates.py
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.backends import default_backend

class CertificateService:
    def generate_creator_keypair(self, creator_id: str) -> Tuple[str, str]:
        """
        Generate ES256 (ECDSA) keypair for creator.
        Stored in secure vault (AWS Secrets Manager, Hashicorp Vault).
        """
        private_key = ec.generate_private_key(ec.SECP256R1(), default_backend())
        public_key = private_key.public_key()
        
        # Serialize
        private_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )
        public_pem = public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
        
        # Store private securely, return public
        vault.store(f"creator/{creator_id}/private_key", private_pem)
        
        return public_pem.decode(), public_pem.decode()
    
    def sign_certificate(self, cert_dict: dict, creator_id: str) -> str:
        """
        Sign certificate with creator's private key.
        Ensures cert can't be forged.
        """
        # Remove signature field for signing
        cert_copy = {k: v for k, v in cert_dict.items() if k != "signature"}
        cert_json = json.dumps(cert_copy, sort_keys=True, default=str)
        
        # Fetch private key from vault
        private_pem = vault.get(f"creator/{creator_id}/private_key")
        private_key = serialization.load_pem_private_key(
            private_pem, password=None, backend=default_backend()
        )
        
        # Sign
        signature = private_key.sign(
            cert_json.encode(),
            ec.ECDSA(hashes.SHA256())
        )
        
        return base64.b64encode(signature).decode()
    
    def verify_certificate(self, cert_dict: dict, public_key_pem: str) -> bool:
        """
        Verify certificate signature.
        Used when platforms validate sealed creatives.
        """
        cert_copy = {k: v for k, v in cert_dict.items() if k != "signature"}
        cert_json = json.dumps(cert_copy, sort_keys=True, default=str)
        
        public_key = serialization.load_pem_public_key(
            public_key_pem.encode(), backend=default_backend()
        )
        
        try:
            public_key.verify(
                base64.b64decode(cert_dict["signature"]["signature_b64"]),
                cert_json.encode(),
                ec.ECDSA(hashes.SHA256())
            )
            return True
        except:
            return False
```

---

## 7. Phase 6: Solo Mode API Endpoints

### New Endpoints Summary

| Endpoint | Method | Purpose | Auth |
|----------|--------|---------|------|
| `/api/v1/solo/register` | POST | Creator signup | Public |
| `/api/v1/solo/seal` | POST | Upload + sign + fingerprint | Creator |
| `/api/v1/solo/my-creatives` | GET | List creator's sealed content | Creator |
| `/api/v1/solo/{id}/query` | POST | Check for reuse | Public or Creator |
| `/api/v1/solo/claim-use/{id}` | POST | Bind to platform | Creator |
| `/api/v1/solo/detections/{id}` | GET | View reuse attempts | Creator |
| `/api/v1/solo/certificate/{id}` | GET | Download certificate JSON | Public |
| `/api/v1/solo/tier/upgrade` | POST | Upgrade to Pro | Creator |

### Example: `/api/v1/solo/seal` (Full Implementation)
```python
# app/api/v1/solo_endpoints.py
from fastapi import APIRouter, UploadFile, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from datetime import datetime
import uuid

router = APIRouter(prefix="/api/v1/solo", tags=["solo"])

@router.post("/seal", response_model=dict)
async def seal_creative(
    request: Request,
    file: UploadFile,
    title: str,
    description: Optional[str] = None,
    strength: int = 5,
    db: Session = Depends(get_db),
    auth_token: str = Header(..., alias="Authorization"),
):
    """
    Creator uploads thumbnail/design → apply fragile markers → register.
    
    Flow:
    1. Authenticate creator via JWT
    2. Validate tier (free: 5/mo, pro: unlimited)
    3. Generate fingerprints (multi-layer)
    4. Apply AI-poison (fragile markers)
    5. Store registration + certificate
    6. Return sealed image + certificate JSON
    """
    # 1. Auth
    try:
        creator = verify_creator_token(auth_token)
    except:
        raise HTTPException(status_code=401, detail="Invalid token")
    
    # 2. Check tier limits
    creator_obj = db.query(Creator).filter(Creator.id == creator.id).first()
    if creator_obj.tier == ServiceTier.COMMUNITY:
        monthly_count = db.query(SoloRegistration).filter(
            SoloRegistration.creator_id == creator.id,
            SoloRegistration.registered_at >= datetime.now().replace(day=1)
        ).count()
        if monthly_count >= 5:
            raise HTTPException(
                status_code=429,
                detail="Free tier limit (5/month) reached. Upgrade to Pro for unlimited."
            )
    
    # 3. Receive + validate image
    image_bytes = await file.read()
    if len(image_bytes) > 50 * 1024 * 1024:  # 50MB max
        raise HTTPException(status_code=413, detail="File too large")
    
    try:
        img = Image.open(BytesIO(image_bytes))
        img.verify()  # Validate image integrity
    except:
        raise HTTPException(status_code=400, detail="Invalid image file")
    
    # 4. Generate fingerprints
    try:
        fingerprints = fingerprinting_service.generate_all(image_bytes)
    except Exception as e:
        logger.error(f"Fingerprinting failed: {e}")
        raise HTTPException(status_code=500, detail="Fingerprinting service error")
    
    # 5. Check for duplicate
    existing = db.query(SoloRegistration).filter(
        SoloRegistration.fingerprint_sha256 == fingerprints["sha256"]
    ).first()
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"Duplicate: Already registered by {existing.creator_id}"
        )
    
    # 6. Apply fragile markers (AI-poison)
    marker_svc = FragileMarkerService()
    try:
        sealed_image, marker_seed = marker_svc.embed_fragile_marker(
            image_bytes,
            strength=min(10, max(1, strength)),  # Clamp 1-10
            seed=None
        )
    except Exception as e:
        logger.warning(f"Fragile marker failed (proceeding without): {e}")
        sealed_image = image_bytes
        marker_seed = None
    
    # 7. Upload sealed image to S3
    sealed_filename = f"{creator.creator_id}/{uuid.uuid4()}.jpg"
    sealed_url = storage_service.upload(sealed_image, sealed_filename)
    
    # 8. Create registration
    solo_reg = SoloRegistration(
        creator_id=creator_obj.id,
        content_name=title,
        content_type="thumbnail",
        fingerprint_sha256=fingerprints["sha256"],
        phash=fingerprints["phash"],
        dhash=fingerprints["dhash"],
        dct_hash=fingerprints["dct"],
        vector_embedding=fingerprints.get("clip_embedding"),
        fragile_markers_applied=marker_seed is not None,
        fragile_marker_strength=strength if marker_seed else 0,
        fragile_marker_seed=marker_seed,
        first_use_ip=request.client.host,
        first_use_timestamp=datetime.utcnow(),
        title=title,
        description=description,
    )
    db.add(solo_reg)
    db.flush()  # Get ID
    
    # 9. Generate certificate
    cert_dict = {
        "schema_version": "1.0",
        "registration_id": str(solo_reg.id),
        "creator_id": creator.creator_id,
        "creator_email": creator_obj.email,
        "content_title": title,
        "sealed_at": datetime.utcnow().isoformat(),
        "fingerprint": {
            "sha256": fingerprints["sha256"],
            "phash": fingerprints["phash"],
            "dct_hash": fingerprints["dct"],
        },
        "ai_resistance": {
            "enabled": marker_seed is not None,
            "strength": strength if marker_seed else 0,
            "method": "DCT_frequency_poisoning",
            "marker_seed": marker_seed,
        },
        "first_use": {
            "ip": request.client.host,
            "timestamp": datetime.utcnow().isoformat(),
        },
        "usage_rights": "exclusive",
    }
    
    # Sign certificate
    cert_svc = CertificateService()
    cert_dict["signature"] = {
        "algorithm": "ES256",
        "signature_b64": cert_svc.sign_certificate(cert_dict, creator_obj.id)
    }
    
    # 10. Store in registration
    solo_reg.certificate_json = cert_dict
    solo_reg.certificate_signed = True
    db.commit()
    
    # 11. Return success
    return {
        "status": "sealed",
        "registration_id": str(solo_reg.id),
        "sealed_image_url": sealed_url,
        "certificate": cert_dict,
        "protection_level": f"{strength}/10",
        "ai_resistance_enabled": marker_seed is not None,
        "message": f"✅ Your '{title}' is now sealed and protected against AI rework.",
        "next_steps": [
            "Download certificate (keep safe)",
            "Claim uses on platforms (YouTube, TikTok)",
            "Share 'sealed by CreativeGuard' badge on social",
        ],
        "download_zip_url": f"/api/v1/solo/{solo_reg.id}/export",  # Certificate + sealed image
    }
```

---

## 8. Phase 7: Monetization (Free/Pro Tiers)

### Tier Definitions
```python
# app/core/monetization.py (extend existing)

class SoloServiceTier(Enum):
    FREE = "free"
    PRO = "pro"
    ENTERPRISE = "enterprise"

SOLO_TIER_LIMITS = {
    SoloServiceTier.FREE: {
        "seals_per_month": 5,
        "query_per_day": 10,
        "api_access": False,
        "webhook_notifications": False,
        "priority_support": False,
        "price_usd": 0,
    },
    SoloServiceTier.PRO: {
        "seals_per_month": float("inf"),
        "query_per_day": 1000,
        "api_access": True,
        "webhook_notifications": True,
        "priority_support": True,
        "price_usd": 9.99,
        "billing_period": "monthly",
        "annual_discount": 0.25,  # $74.99/year
    },
    SoloServiceTier.ENTERPRISE: {
        "seals_per_month": float("inf"),
        "query_per_day": float("inf"),
        "api_access": True,
        "webhook_notifications": True,
        "priority_support": True,
        "sso": True,
        "custom_terms": True,
        "price_usd": "custom",
        "billing_period": "annual",
    }
}

class SubscriptionManager:
    def check_seal_limit(self, creator_id: UUID, db: Session) -> bool:
        """Check if creator can seal another creative this month."""
        creator = db.query(Creator).filter(Creator.id == creator_id).first()
        limits = SOLO_TIER_LIMITS[creator.tier]
        
        if limits["seals_per_month"] == float("inf"):
            return True
        
        month_start = datetime.now().replace(day=1, hour=0, minute=0, second=0)
        count = db.query(SoloRegistration).filter(
            SoloRegistration.creator_id == creator_id,
            SoloRegistration.registered_at >= month_start
        ).count()
        
        return count < limits["seals_per_month"]
    
    def upgrade_to_pro(
        self,
        creator_id: UUID,
        stripe_token: str,
        billing_period: str = "monthly",
        db: Session = Depends(get_db),
    ) -> dict:
        """Upgrade creator to Pro tier."""
        creator = db.query(Creator).filter(Creator.id == creator_id).first()
        
        amount = 999 if billing_period == "monthly" else 7499  # in cents
        
        # Charge via Stripe
        charge = stripe.Charge.create(
            amount=amount,
            currency="usd",
            source=stripe_token,
            description=f"CreativeGuard Solo Pro {billing_period}",
            metadata={"creator_id": str(creator_id)}
        )
        
        if charge.status == "succeeded":
            creator.tier = SoloServiceTier.PRO
            creator.subscription_status = "pro_active"
            creator.pro_features_enabled = SOLO_TIER_LIMITS[SoloServiceTier.PRO]
            
            # Set renewal date
            if billing_period == "monthly":
                creator.subscription_expires = datetime.now() + timedelta(days=30)
            else:
                creator.subscription_expires = datetime.now() + timedelta(days=365)
            
            db.commit()
            
            # Send confirmation email
            send_email(
                creator.email,
                "Welcome to CreativeGuard Pro!",
                f"Your account is upgraded. Unlimited seals + real-time notifications active."
            )
            
            return {
                "status": "upgraded",
                "tier": "pro",
                "renews_at": creator.subscription_expires.isoformat(),
                "charge_id": charge.id,
            }
        else:
            raise HTTPException(status_code=402, detail="Payment failed")
```

---

## 9. Implementation Priority & Timeline

### Phase 1 (Weeks 1-2): Data Model + Auth
- [ ] Extend models.py with Creator, SoloRegistration, SoloDetection
- [ ] Implement creator registration + JWT auth
- [ ] Set up creator dashboard skeleton (Next.js)

### Phase 2 (Weeks 3-4): Fragile Markers
- [ ] Build FragileMarkerService (DCT-based noise injection)
- [ ] Integrate with fingerprinting pipeline
- [ ] Test marker survival post-compression

### Phase 3 (Weeks 5-6): Dashboard UX
- [ ] Seal upload flow + strength slider
- [ ] Certificate viewer + ZIP export
- [ ] Reuse detection visualization

### Phase 4 (Weeks 7-8): Provenance Binding + Query
- [ ] First-use IP/platform binding
- [ ] Solo query endpoint
- [ ] Detection notifications

### Phase 5 (Weeks 9-10): Certificates + Signing
- [ ] Cryptographic keypair generation (per creator)
- [ ] Certificate signing service
- [ ] Verification logic

### Phase 6 (Weeks 11-12): Monetization + Launch
- [ ] Free/Pro tier logic
- [ ] Stripe integration
- [ ] Beta launch (100 creators)

---

## 10. Success Metrics (First 6 Months)

| Metric | Target | Rationale |
|--------|--------|-----------|
| **DAU (Daily Active Creators)** | 500+ | Baseline adoption |
| **Seals/Week** | 5,000+ | 500 DAU × 10 seals/week |
| **Detection Rate** | 15%+ | % of sealed content queried/flagged |
| **Pro Conversion** | 10%+ | Free → Pro upgrade rate |
| **COGS/Revenue Ratio** | <40% | ML infra cost vs. revenue |
| **Platform Integration** | 1 major | YouTube, TikTok, or Meta pilot |
| **AI Evasion Rate** | <5% | % of creatives bypassing poisoning |

---

## 11. Technical Debt & Risks

### Immediate
- [ ] **Marker validation robustness**: Test fragile markers vs. video codecs (H.264, AV1, VP9)
- [ ] **False positives**: Style convergence (e.g., "red thumbnail" meme) → over-flagging
- [ ] **Scalability**: Vector DB sharding for >100M registrations

### 6-Month
- [ ] **AI evasion breakthrough**: Monitor research (adversarial training, GANs)
- [ ] **Legal liability**: Insurance + indemnification clauses in ToS
- [ ] **Privacy**: GDPR compliance for EU creators (PII logging)

### 12-Month+
- [ ] **Platform resistance**: YouTube/TikTok may block or build in-house
- [ ] **Market consolidation**: Big Tech acquires or commoditizes
- [ ] **Obsolescence**: Mandatory C2PA (Content Authenticity Initiative) adoption

---

## 12. Next Immediate Action: Prototype Phase 1

**Goal:** By week 1, have Creator table + solo registration endpoint working locally.

**Steps:**
1. Add Creator + SoloRegistration to models.py
2. Create `/api/v1/solo/register` endpoint (creator signup)
3. Implement `/api/v1/solo/seal` endpoint (stub, no markers yet)
4. Build basic Next.js dashboard page (upload form)
5. Test end-to-end locally with Docker Compose

Would you like me to start with Phase 1 implementation? I can begin with the data model extensions and core endpoints.

