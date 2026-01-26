"""
Monetization models and revenue tracking for CreativeGuard.

This module captures the revenue vectors identified in the "Untapped Opportunities"
assessment and provides the foundation for multi-tier pricing, data products, and
licensing marketplace integration.

Document Reference: THREAT_MODEL_AND_MONETIZATION.md
"""

from enum import Enum
from typing import Optional, Dict, Any
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class RevenueStream(str, Enum):
    """
    Core revenue streams for CreativeGuard (v0.1.0+).
    
    Ordered by immediate implementation priority.
    """
    
    # ✅ Implemented in v0.1.0
    PER_CALL_VALIDATION = "api_per_call"
    """
    Standard API usage model: charge per validation request.
    Simplest model; already in place via basic pricing.
    """
    
    # 🟡 Planned for v0.2.0 (Q1 2026)
    ENTERPRISE_SLA = "enterprise_guarantee"
    """
    Premium SLA contracts for platforms.
    Ensures sub-100ms latency, dedicated support, uptime guarantees.
    Estimated: 2-3x markup over standard pricing.
    """
    
    APPEAL_SUPPORT = "legal_grade_support"
    """
    Premium appeals & legal support services.
    Includes DMCA automation, counsel templates, co-representation.
    Estimated: $5-50K per platform per month.
    """
    
    # 🔲 Future (v0.2.0+)
    MARKETPLACE_COMMISSION = "license_transfer_commission"
    """
    Commission on creator-to-creator license transfers.
    Creators can sell/trade thumbnail reuse rights via marketplace.
    Estimated: 15-25% commission on transfers.
    """
    
    DATA_INSIGHTS = "behavioral_analytics"
    """
    Anonymized behavioral data products.
    - Trend analytics for creators (reuse patterns)
    - Fraud signals for platforms (detection improvements)
    - Content uniqueness metrics for advertisers
    Estimated: $10-50K per platform per month.
    """


class ServiceTier(str, Enum):
    """
    Subscription tiers for platform partners and creators.
    """
    
    FREE = "community"
    """
    Community tier: limited API calls, 24h support SLA, self-service only.
    Use case: indie creators, small platforms.
    Pricing: $0/month (freemium).
    """
    
    PRO = "creator_pro"
    """
    Creator Pro tier: 10K calls/month, priority support, appeals queue.
    Use case: mid-scale creators, emerging platforms.
    Pricing: $99/month or $0.01/call (whichever is cheaper).
    """
    
    ENTERPRISE = "platform_partner"
    """
    Enterprise tier: unlimited calls, 1h support SLA, dedicated account manager.
    Use case: YouTube, TikTok, Twitch, Discord equivalents.
    Pricing: Custom (typically $50-500K per year).
    """


class LicenseType(str, Enum):
    """
    Licensing tiers for registered content (copyright owner perspective).
    
    Determines enforcement level and reuse allowance.
    """
    
    SINGLE_USE = "single_upload_only"
    """
    Content registered for single platform/upload. Strictest enforcement.
    Any match = BLOCK automatically.
    Use case: highly sensitive IP (unreleased movies, proprietary designs).
    """
    
    SERIES = "series_registration"
    """
    Content registered as part of a series (e.g., all episodes of a show).
    Matches within series = ALLOW (licensed reuse).
    Matches outside series = BLOCK.
    Use case: creators licensing their own content across platforms.
    """
    
    BRAND = "brand_assets"
    """
    Content is brand asset (logos, templates). Flexible reuse allowed.
    Only extreme variations (>95% similarity) = BLOCK.
    Use case: licensing agencies, brand partnerships.
    """


class PricingModel:
    """
    Calculates pricing based on tier, usage, and revenue stream.
    
    Future: Pull pricing from database/config service for A/B testing.
    """
    
    # Standard per-call pricing (in USD cents)
    PRICING_PER_CALL = {
        ServiceTier.FREE: 0.0,           # Freemium (limited)
        ServiceTier.PRO: 0.001,          # $0.001/call
        ServiceTier.ENTERPRISE: 0.0005,  # Enterprise discount
    }
    
    # Monthly subscription minimums (if tier is subscription-based)
    MONTHLY_MINIMUMS = {
        ServiceTier.FREE: 0.0,
        ServiceTier.PRO: 99.0,
        ServiceTier.ENTERPRISE: 5000.0,
    }
    
    # Call limits per tier per month
    CALL_LIMITS = {
        ServiceTier.FREE: 100,
        ServiceTier.PRO: 10000,
        ServiceTier.ENTERPRISE: float('inf'),
    }
    
    @staticmethod
    def calculate_call_cost(
        tier: ServiceTier,
        num_calls: int,
        revenue_stream: RevenueStream = RevenueStream.PER_CALL_VALIDATION,
    ) -> float:
        """
        Calculate cost for a given tier and number of calls.
        
        Args:
            tier: ServiceTier (FREE, PRO, ENTERPRISE)
            num_calls: Number of validation calls
            revenue_stream: Which revenue stream to use (future: multi-stream pricing)
        
        Returns:
            Total cost in USD
        """
        if tier == ServiceTier.FREE:
            # Freemium: track but don't charge
            return 0.0
        
        per_call_cost = PricingModel.PRICING_PER_CALL.get(tier, 0.001)
        call_cost = num_calls * per_call_cost
        
        # Compare to monthly minimum
        monthly_minimum = PricingModel.MONTHLY_MINIMUMS.get(tier, 0.0)
        
        return max(call_cost, monthly_minimum)
    
    @staticmethod
    def calculate_sla_markup(
        base_cost: float,
        sla_tier: Optional[str] = None,
    ) -> float:
        """
        Calculate SLA upcharge for enterprise commitments.
        
        Args:
            base_cost: Base validation cost
            sla_tier: SLA level ("standard" | "premium" | "dedicated")
        
        Returns:
            Total cost with SLA markup
        """
        sla_markups = {
            "standard": 1.0,      # No markup
            "premium": 2.5,       # 2.5x markup (sub-50ms, 99.95% uptime)
            "dedicated": 5.0,     # 5x markup (dedicated infra, 99.99% uptime)
        }
        
        markup = sla_markups.get(sla_tier, 1.0)
        return base_cost * markup


class RevenueEvent:
    """
    Represents a monetizable event (validation, appeal, data query, etc.).
    
    Logged to database for revenue tracking and analytics.
    """
    
    def __init__(
        self,
        event_type: RevenueStream,
        platform: str,
        api_key: str,
        tier: ServiceTier,
        cost_usd_cents: float,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """
        Initialize a revenue event.
        
        Args:
            event_type: Which revenue stream
            platform: Platform identifier (youtube, tiktok, etc.)
            api_key: API key for billing
            tier: Service tier used
            cost_usd_cents: Cost in cents
            metadata: Additional event data (validation_id, license_type, etc.)
        """
        self.event_type = event_type
        self.platform = platform
        self.api_key = api_key
        self.tier = tier
        self.cost_usd_cents = cost_usd_cents
        self.timestamp = datetime.utcnow()
        self.metadata = metadata or {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for database storage."""
        return {
            "event_type": self.event_type.value,
            "platform": self.platform,
            "api_key": self.api_key,
            "tier": self.tier.value,
            "cost_usd_cents": self.cost_usd_cents,
            "timestamp": self.timestamp,
            "metadata": self.metadata,
        }


# ============================================================================
# FUTURE: Revenue Roadmap (v0.2.0+)
# ============================================================================

REVENUE_ROADMAP = """
## Phase 1: Core (v0.1.0 - Sprint 1-2) ✅ IN PROGRESS
- Per-call API pricing (basic tier)
- Platform subscription tiers (FREE, PRO, ENTERPRISE)
- License tracking (schema exists)

## Phase 2: Platform Features (v0.2.0 - Sprint 3-4)
- Enterprise SLA pricing
- Premium appeal support services
- Real-time usage analytics dashboard
- Estimated additional revenue: +$500K-2M annually

## Phase 3: Data Monetization (v0.2.0 - v0.3.0)
- Behavioral insights data product (anonymized reuse patterns)
- Licensing marketplace (creator-to-creator transfers)
- White-label dashboard for platforms
- Estimated additional revenue: +$2M-10M annually (data/marketplace)

## Phase 4: AI/Advanced Services (v0.3.0+)
- Automated DMCA generation
- Counsel integration (legal marketplace)
- Reputation scoring for creators
- Advanced appeals ML
- Estimated additional revenue: +$5M+ annually (if scaled)

## TAM Expansion (Long-term)
- Content ID competitor positioning
- YouTubeID-like marketplace
- Creator economy infrastructure
- Estimated TAM: $500M-2B (5-year horizon)
"""


class RevenueTracker:
    """
    Centralized revenue event tracker (stub for future implementation).
    
    Will log all monetizable events to database and provide analytics.
    """
    
    @staticmethod
    def track_validation(
        platform: str,
        api_key: str,
        tier: ServiceTier,
        validation_id: str,
        license_type: Optional[LicenseType] = None,
    ) -> RevenueEvent:
        """
        Track a validation API call as a revenue event.
        
        Args:
            platform: Platform making the call
            api_key: API key used
            tier: Service tier
            validation_id: Validation request ID
            license_type: License tier (if matched)
        
        Returns:
            RevenueEvent object (to be logged to database)
        """
        cost = PricingModel.calculate_call_cost(tier)
        
        event = RevenueEvent(
            event_type=RevenueStream.PER_CALL_VALIDATION,
            platform=platform,
            api_key=api_key,
            tier=tier,
            cost_usd_cents=cost * 100,  # Convert to cents
            metadata={
                "validation_id": validation_id,
                "license_type": license_type.value if license_type else None,
            },
        )
        
        logger.info(f"Revenue event tracked: {event.to_dict()}")
        return event
    
    @staticmethod
    def track_appeal(
        platform: str,
        api_key: str,
        tier: ServiceTier,
        appeal_id: str,
        appeal_type: str,  # "standard" | "premium_support"
    ) -> RevenueEvent:
        """Track an appeal submission as a revenue event."""
        # Appeals on PRO+ tiers incur charges
        cost = 5.0 if tier in [ServiceTier.PRO, ServiceTier.ENTERPRISE] else 0.0
        
        if appeal_type == "premium_support":
            cost += 50.0  # Additional fee for legal support
        
        event = RevenueEvent(
            event_type=RevenueStream.APPEAL_SUPPORT,
            platform=platform,
            api_key=api_key,
            tier=tier,
            cost_usd_cents=cost * 100,
            metadata={
                "appeal_id": appeal_id,
                "appeal_type": appeal_type,
            },
        )
        
        logger.info(f"Appeal revenue event tracked: {event.to_dict()}")
        return event


# ============================================================================
# Example Usage (for testing)
# ============================================================================

if __name__ == "__main__":
    # Example 1: Calculate per-call cost
    pro_cost = PricingModel.calculate_call_cost(ServiceTier.PRO, 5000)
    print(f"PRO tier (5K calls): ${pro_cost:.2f}")
    
    # Example 2: Track a validation
    event = RevenueTracker.track_validation(
        platform="youtube",
        api_key="test-key",
        tier=ServiceTier.PRO,
        validation_id="validation-123",
        license_type=LicenseType.SINGLE_USE,
    )
    print(f"Revenue event: {event.to_dict()}")
    
    # Example 3: Enterprise SLA markup
    base = 1000.0  # $1000
    with_sla = PricingModel.calculate_sla_markup(base, "premium")
    print(f"Base cost: ${base}, with premium SLA: ${with_sla:.2f}")
