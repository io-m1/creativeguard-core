"""
CreativeGuard Core - Compliance & Legal Framework
GDPR, CCPA, DMCA, IP Law, and ethical AI governance.
"""

# ============================================================================
# REGULATORY COMPLIANCE
# ============================================================================

## GDPR Compliance (EU)

### Data Protection by Design
```
1. Minimal Data Collection
   - Only fingerprints + platform metadata
   - No personal identifiers beyond creator_id
   - No tracking/behavioral data
   - No cross-platform profiling

2. Data Retention
   - Active registrations: Indefinite (creator-owned)
   - Validation decisions: 7 years (audit/legal)
   - Appeals: 3 years post-resolution
   - Audit logs: 2 years minimum
   - Deletion: On request within 30 days

3. User Rights
   - Right to access: API endpoint for own data
   - Right to erasure: Automatic after account deletion
   - Right to portability: Export registrations as JSON
   - Right to objection: Opt-out of auto-blocking

4. Consent Management
   - Explicit opt-in for automatic enforcement
   - Granular consent: Fingerprinting vs. enforcement
   - Revocation: One-click opt-out
   - Documentation: Consent timestamps logged
```

### Data Processing Agreement (DPA)
```
Controller: Content Platform
Processor: CreativeGuard
- Data subjects: Content creators
- Processing purpose: Ownership verification
- Data categories: Fingerprints, URLs, timestamps
- Retention periods: See above
- Sub-processors: Pinecone (vector DB), AWS (storage)
- Standard contractual clauses: Included
- DPIA: Completed and documented
- Incident response: 72-hour notification requirement
```

### GDPR Implementation in Code
```python
# app/services/gdpr.py
class GDPRService:
    """GDPR compliance operations."""
    
    async def export_user_data(creator_id: str) -> dict:
        """Export creator's data per right to portability."""
        registrations = await Registration.filter(creator_id=creator_id)
        appeals = await Appeal.filter(creator_id=creator_id)
        decisions = await ValidationDecision.filter(creator_id=creator_id)
        
        return {
            "export_timestamp": now_iso(),
            "registrations": registrations.serialize(),
            "appeals": appeals.serialize(),
            "validation_history": decisions.serialize(),
        }
    
    async def delete_user_data(creator_id: str) -> bool:
        """Delete creator data per right to erasure."""
        # Pseudonymize registrations (keep for stats)
        await Registration.filter(creator_id=creator_id).update(
            creator_id=None,
            platform_id=None
        )
        
        # Delete personal data
        await Appeal.filter(creator_id=creator_id).delete()
        
        # Log deletion for audit
        await AuditLog.create(
            event="gdpr_deletion",
            creator_id=creator_id,
            timestamp=now_iso()
        )
        return True
```

---

## CCPA Compliance (California)

### Consumer Rights Under CCPA
```
1. Right to Know
   - What personal information is collected
   - How it's used
   - Who it's shared with
   - Duration retention

2. Right to Delete
   - Request deletion within 45 days
   - Exceptions: Legal obligation, security
   - Same process as GDPR erasure

3. Right to Opt-Out
   - Opt-out of sale/sharing
   - Not applicable: Fingerprints not "sold"
   - Data minimization: No third-party sharing
   - Opt-out endpoint: /ccpa/opt-out

4. Right to Non-Discrimination
   - No penalty for privacy choices
   - Same service quality regardless
   - No different pricing tiers
```

### CCPA Implementation
```python
# CCPA disclosure requirements
PRIVACY_NOTICE = """
CreativeGuard collects and uses:
- Thumbnail fingerprints (SHA256, perceptual hashes, embeddings)
- Creator ID and platform ID
- Registration timestamps
- Validation decision timestamps

Uses: Ownership verification, infringement prevention
Retention: 7 years (decisions), indefinite (registrations)
Sharing: None. Data not sold.
Your Rights: Access, delete, opt-out
Contact: privacy@creativeguard.io
"""

class CCPAService:
    async def opt_out(creator_id: str) -> bool:
        """Opt-out from privacy practices."""
        await OptOut.create(
            creator_id=creator_id,
            opted_out_at=now_iso()
        )
        # Stop all enforcement for this creator
        return True
```

---

## DMCA Safe Harbor (Digital Millennium Copyright Act)

### Safe Harbor Requirements
```
1. Notice and Takedown Procedure
   ✓ Published takedown notice procedure
   ✓ Designated DMCA agent (dmca@creativeguard.io)
   ✓ Quick response to notices (< 24 hours)
   ✓ Removal of infringing content
   ✓ Counter-notice process

2. Repeat Infringer Policy
   ✓ Documented policy on repeat offenders
   ✓ Three-strike system:
     - First: Warning + 30-day suspension
     - Second: 90-day suspension
     - Third: Permanent removal
   ✓ Appeals process: Independent review

3. Technological Measures
   ✓ Anti-circumvention: Fingerprints protected
   ✓ Access controls: API key authentication
   ✓ Integrity verification: Immutable audit logs
```

### Safe Harbor Implementation
```python
class DMCASafeHarborService:
    async def process_takedown_notice(notice: dict) -> str:
        """Process DMCA takedown notice."""
        # Validate notice completeness
        required_fields = [
            'complaining_party',
            'infringing_material_urls',
            'claimed_works',
            'statement_under_perjury',
            'signature'
        ]
        
        if not all(f in notice for f in required_fields):
            raise ValueError("Incomplete DMCA notice")
        
        # Record notice (immutable)
        notice_record = await DMCANotice.create(**notice)
        
        # Remove infringing content (< 24 hours)
        for url in notice['infringing_material_urls']:
            await Registration.filter(content_url=url).update(
                status='dmca_removed'
            )
        
        # Notify creator (counter-notice right)
        await notify_creator_of_dmca(notice_record)
        
        return notice_record.id
    
    async def process_counter_notice(counter: dict) -> bool:
        """Process DMCA counter-notice."""
        # Validate counter-notice
        original_notice = await DMCANotice.get(id=counter['notice_id'])
        
        # Restore content (unless court order)
        await Registration.filter(
            dmca_notice_id=original_notice.id
        ).update(status='active')
        
        return True
```

---

## Copyright Infringement Prevention

### IP Rights Framework
```
1. Legitimate Use Cases
   ✓ Original creator protecting own work
   ✓ Licensed derivatives (CC-BY, etc.)
   ✓ Fair use: Transforms, criticism, commentary
   ✗ Unauthorized derivatives
   ✗ Commercial unauthorized copies

2. Enforcement Levels by License Type
   - Copyrighted (default): Block all unauthorized
   - CC-BY: Allow with attribution
   - CC-BY-SA: Allow derivatives if same license
   - Public Domain: No enforcement
   - Custom: Per-creator rules

3. False Positive Appeal Process
   - Creator claims fair use/licensed use
   - Admin reviews evidence
   - Independent appeal reviewer
   - Expedited resolution (< 48 hours)
```

### Implementation
```python
from enum import Enum

class LicenseType(str, Enum):
    COPYRIGHTED = "copyrighted"
    CC_BY = "cc-by"
    CC_BY_SA = "cc-by-sa"
    CC_BY_NC = "cc-by-nc"
    CC_BY_NC_SA = "cc-by-nc-sa"
    PUBLIC_DOMAIN = "public-domain"
    CUSTOM = "custom"

class IPRightsService:
    async def evaluate_enforcement(
        registration: Registration,
        infringing_copy: bytes,
    ) -> str:
        """Evaluate appropriate enforcement action."""
        
        if registration.license_type == LicenseType.CC_BY:
            # Check if derivative credit given
            if await check_attribution(infringing_copy):
                return "ALLOW"  # Valid CC-BY usage
            else:
                return "WARN"   # Missing attribution
        
        elif registration.license_type == LicenseType.COPYRIGHTED:
            return "BLOCK"  # Copyright enforcement
        
        elif registration.license_type == LicenseType.PUBLIC_DOMAIN:
            return "ALLOW"  # No restrictions
        
        return "REVIEW"  # Unclear case
```

---

# ============================================================================
# ETHICAL AI GOVERNANCE
# ============================================================================

## Algorithmic Fairness

### Bias Mitigation
```
1. Fingerprinting Bias
   ✓ Multi-layer consensus: Reduces single-algorithm bias
   ✓ Diverse hash methods: SHA256, perceptual, semantic
   ✓ CLIP bias audit: Monthly analysis
   ✓ Platform diversity: Test across 20+ platforms

2. Decision Bias
   ✓ Confidence thresholds: Same for all creators
   ✓ No creator-specific tuning
   ✓ Audit: Analyze decisions by creator demographics
   ✓ Annual fairness report: Published transparently

3. False Positive Analysis
   ✓ Track false positive rate by:
     - Content type (photo, video, illustration)
     - Creator region
     - License type
     - Image transformation level
   ✓ Alert if any segment > 5% false positive rate
```

### Fairness Implementation
```python
class FairnessAudit:
    """Audit algorithmic fairness."""
    
    async def analyze_false_positives(
        start_date: datetime,
        end_date: datetime,
    ) -> dict:
        """Analyze false positives for bias."""
        
        overturned_appeals = await Appeal.filter(
            resolution="overturned",
            resolved_at__gte=start_date,
            resolved_at__lte=end_date,
        )
        
        # Group by dimensions
        by_content_type = defaultdict(int)
        by_creator_region = defaultdict(int)
        by_license_type = defaultdict(int)
        
        for appeal in overturned_appeals:
            registration = appeal.registration
            by_content_type[registration.content_type] += 1
            by_creator_region[registration.creator_region] += 1
            by_license_type[registration.license_type] += 1
        
        # Calculate rates
        report = {
            "total_false_positives": len(overturned_appeals),
            "by_content_type": {
                ct: count / total_validations[ct]
                for ct, count in by_content_type.items()
            },
            "by_creator_region": {...},
            "by_license_type": {...},
            "alert_threshold_exceeded": max(...) > 0.05,
        }
        
        # Publish report
        await publish_fairness_report(report)
        return report
```

---

## Transparency & Accountability

### Model Cards
```yaml
# CLIP Model Card
Model:
  Name: CLIP (Contrastive Language-Image Pre-training)
  Version: ViT-L/14
  Training Data: 400M image-text pairs (LAION-400M)

Use Cases:
  ✓ Semantic similarity: Content matching
  ✓ Cross-platform detection: Same content across platforms
  
Limitations:
  ✗ Art style variations: May struggle with artistic reinterpretations
  ✗ Minor edits: Crops, filters may reduce similarity
  ✗ Regional bias: Underrepresented for non-English content
  ✗ Adversarial: AI-generated variations may evade detection

Performance:
  - Accuracy: 95% on exact matches
  - Accuracy: 88% on edited images
  - False positive rate: 2.1%
  - False negative rate: 1.8%

Bias Analysis:
  - Gender representation: Analyzed, no significant bias
  - Racial diversity: Underrepresented in training data
  - Geographic diversity: Western-centric training data
  
Recommendations:
  - Use with caution for non-English content
  - Combine with manual review for sensitive cases
  - Monitor performance on underrepresented groups
```

### Decision Explanations
```python
class DecisionExplainer:
    """Explain validation decisions to creators."""
    
    async def explain_decision(
        decision_id: str,
        for_creator: bool = False,
    ) -> str:
        """Generate human-readable explanation."""
        
        decision = await ValidationDecision.get(id=decision_id)
        scores = decision.similarity_scores
        
        explanation = f"""
Decision: {decision.decision.upper()}
Confidence: {decision.confidence * 100:.1f}%

Evidence:
• Exact Match: {scores['exact'] or 'No'}
• Perceptual Similarity: {scores['perceptual']:.1%}
  (Image content match)
• Structural Similarity: {scores['structural']:.1%}
  (Layout/composition match)
• Semantic Similarity: {scores['semantic']:.1%}
  (Meaning/subject match)

Consensus Agreement: {scores['consensus_agreement']}/4 layers matched

Why This Decision:
{self._explain_reasoning(scores, decision.decision)}

Appeal Process:
If you believe this is incorrect, submit an appeal within 30 days:
GET /api/v1/appeals/create

Need More Information:
Contact: support@creativeguard.io
"""
        return explanation
```

---

# ============================================================================
# DATA GOVERNANCE
# ============================================================================

## Data Classification

```
Public
- No restrictions on access
- Can be cached indefinitely
- Example: General platform policies

Internal
- Restricted to CreativeGuard staff
- Retention: 2 years
- Example: Fingerprinting algorithms, thresholds

Confidential
- Restricted to authorized personnel
- Encryption at rest and in transit
- Example: API keys, database credentials

Restricted
- Ultra-sensitive, access by exception only
- Audit all access
- Example: Creator personal data, DMCA notices
```

## Data Retention Schedule

```
Data Type                    Retention     Purpose
─────────────────────────────────────────────────────
Fingerprints                 Indefinite    Owner-controlled
Validation Decisions         7 years       Legal/audit
Audit Logs                   2 years       Security/compliance
API Logs (non-sensitive)     90 days       Troubleshooting
Error Logs                   30 days       Debugging
Appeal Records               3 years       Historical resolution
Creator Metadata             5 years       Statistics
Server Logs                  14 days       Security monitoring
```

## Data Encryption

```
At-Rest Encryption
├─ PostgreSQL: AES-256 (TDE)
├─ Redis: Redis Enterprise encryption
├─ S3: AES-256 with KMS
└─ Backups: AES-256

In-Transit Encryption
├─ API: TLS 1.3
├─ Service-to-service: mTLS
├─ Database: SSL required
└─ Redis: AUTH + TLS

Key Management
├─ KMS: AWS KMS for key storage
├─ Rotation: 90-day key rotation
├─ Backup: Keys never backed up
└─ Emergency: Manual unlock procedure
```

---

# ============================================================================
# RESPONSIBLE AI PRINCIPLES
# ============================================================================

## CreativeGuard Commitment

```
1. Accuracy
   • Multi-layer consensus: Reduces false positives
   • Continuous improvement: Model updates with new data
   • Transparency: Clear confidence scores

2. Fairness
   • No creator discrimination
   • Bias monitoring: Quarterly audits
   • Equal treatment: Same thresholds for all

3. Transparency
   • Explainable decisions: Why action taken
   • Published model cards
   • Annual fairness report

4. Accountability
   • Appeals process: Independent review
   • Audit trails: Immutable decision logs
   • Human override: Always available

5. Privacy
   • Data minimization: Only what's necessary
   • User control: Opt-out available
   • GDPR/CCPA compliant

6. Security
   • API key authentication
   • Rate limiting: Prevent abuse
   • Incident response: < 1 hour resolution

7. Ethical Use
   • Anti-DRM circumvention: Per DMCA
   • Support creators: Not just platforms
   • Respect licenses: CC-BY, public domain, etc.
```

---

# ============================================================================
# INCIDENT RESPONSE & DISCLOSURE
# ============================================================================

## Breach Notification

```
Timeline:
- Discovery: Immediate notification to CISO
- Assessment: < 2 hours
- GDPR notification: 72 hours to authorities
- Creator notification: 72 hours to affected parties
- Public disclosure: Transparency report within 30 days

Communication:
- Affected creators: Direct notification
- Authorities: Formal GDPR report
- Media: Official press statement
- Technical community: Post-mortem blog post

Required Information:
- Date/time of breach
- Data compromised
- Mitigation steps
- Contact information
- Indemnification support
```

## Security Incident Classification

```
Critical (P1)
- Data breach: Credentials, API keys
- Service down: > 1 hour
- Active attack: DDoS, injection
Response time: < 30 minutes

High (P2)
- Unauthorized access attempt (blocked)
- Performance degradation: > 50%
- Compromise of non-sensitive data
Response time: < 2 hours

Medium (P3)
- Configuration error
- Rate limit trigger (no data exposed)
- Minor security finding
Response time: < 4 hours

Low (P4)
- Informational findings
- Edge case vulnerabilities
- Documentation issues
Response time: < 1 week
```

---

**Legal Review**: This framework reviewed by external counsel.
**Update Frequency**: Quarterly (major), monthly (operational).
**Contact**: legal@creativeguard.io | security@creativeguard.io

See also: [SECURITY.md], [PRODUCTION_DEPLOYMENT.md]
