"""
Tier & Subscription Management System
=====================================

Complete tier system for creators and platforms with:
1. Creator tiers (COMMUNITY free, PRO paid, ENTERPRISE custom)
2. Platform partner revenue sharing models
3. Regional pricing (PPP adjustments)
4. Usage quota enforcement
5. Stripe integration hooks

This extends app/core/monetization.py with subscription state management.
"""

import json
from enum import Enum
from datetime import datetime, timedelta
from typing import Optional, Dict, List
from dataclasses import dataclass, asdict, field
import logging

logger = logging.getLogger(__name__)


class CreatorTier(str, Enum):
    """Creator subscription tiers."""
    COMMUNITY = "community"  # Free: 50 seals/mo, 200 queries/mo
    PRO = "pro"  # Paid: unlimited seals, ensemble FP, AI-hardening
    ENTERPRISE = "enterprise"  # Custom: white-label, platform integration


class PlatformPartnerTier(str, Enum):
    """Platform partner pricing models."""
    REVENUE_SHARE = "revenue_share"  # % of dispute savings
    PER_VALIDATION = "per_validation"  # Cost per query
    FLAT_MONTHLY = "flat_monthly"  # Fixed monthly fee


@dataclass
class TierLimits:
    """Usage limits and feature access per tier."""
    max_seals_per_month: int
    max_queries_per_month: int
    ai_hardening_enabled: bool
    ensemble_fingerprinting: bool
    dual_markers_enabled: bool
    priority_support: bool
    white_label: bool
    platform_integration: bool
    sla_uptime: float
    custom_hardening: bool = False


# Tier feature matrix
TIER_CONFIGS = {
    CreatorTier.COMMUNITY: TierLimits(
        max_seals_per_month=50,
        max_queries_per_month=200,
        ai_hardening_enabled=False,
        ensemble_fingerprinting=False,
        dual_markers_enabled=False,
        priority_support=False,
        white_label=False,
        platform_integration=False,
        sla_uptime=0.95,
    ),
    CreatorTier.PRO: TierLimits(
        max_seals_per_month=10000,
        max_queries_per_month=50000,
        ai_hardening_enabled=True,
        ensemble_fingerprinting=True,
        dual_markers_enabled=True,
        priority_support=True,
        white_label=False,
        platform_integration=False,
        sla_uptime=0.99,
    ),
    CreatorTier.ENTERPRISE: TierLimits(
        max_seals_per_month=999999,
        max_queries_per_month=999999,
        ai_hardening_enabled=True,
        ensemble_fingerprinting=True,
        dual_markers_enabled=True,
        priority_support=True,
        white_label=True,
        platform_integration=True,
        sla_uptime=0.999,
        custom_hardening=True,
    ),
}

# Regional pricing adjustments (purchasing power parity)
REGIONAL_PRICING = {
    "US": 1.0,
    "EU": 0.9,
    "India": 0.3,
    "Nigeria": 0.2,
    "Kenya": 0.25,
    "Brazil": 0.5,
    "Southeast_Asia": 0.25,
    "Sub_Saharan_Africa": 0.2,
}

# Base pricing per tier
BASE_PRICING = {
    CreatorTier.COMMUNITY: 0.0,
    CreatorTier.PRO: 10.0,  # $10/month
    CreatorTier.ENTERPRISE: 500.0,  # $500+/month (negotiable)
}


@dataclass
class CreatorSubscription:
    """Creator subscription state and quota tracking."""
    creator_id: str
    tier: CreatorTier
    seals_used_this_month: int = 0
    queries_used_this_month: int = 0
    subscription_start: datetime = field(default_factory=datetime.utcnow)
    subscription_end: Optional[datetime] = None
    billing_region: str = "US"
    auto_renew: bool = True
    stripe_customer_id: Optional[str] = None
    stripe_subscription_id: Optional[str] = None
    payment_method: Optional[str] = None
    last_payment_date: Optional[datetime] = None
    trials_remaining: int = 0
    tags: List[str] = field(default_factory=list)  # e.g., ["emerging_market", "partner_pilot"]

    def __post_init__(self):
        # Auto-set end date for paid tiers
        if self.subscription_end is None and self.tier in (CreatorTier.PRO, CreatorTier.ENTERPRISE):
            self.subscription_end = self.subscription_start + timedelta(days=30)

    def can_seal(self) -> bool:
        """Check if creator can seal (within quota)."""
        limits = TIER_CONFIGS[self.tier]
        return self.seals_used_this_month < limits.max_seals_per_month

    def can_query(self) -> bool:
        """Check if creator can query (within quota)."""
        limits = TIER_CONFIGS[self.tier]
        return self.queries_used_this_month < limits.max_queries_per_month

    def is_active(self) -> bool:
        """Check if subscription is currently active."""
        if self.subscription_end:
            return datetime.utcnow() < self.subscription_end
        return True

    def has_feature(self, feature: str) -> bool:
        """Check if tier includes a specific feature."""
        limits = TIER_CONFIGS[self.tier]
        features = {
            "ai_hardening": limits.ai_hardening_enabled,
            "ensemble": limits.ensemble_fingerprinting,
            "dual_markers": limits.dual_markers_enabled,
            "priority_support": limits.priority_support,
            "white_label": limits.white_label,
            "platform_integration": limits.platform_integration,
            "custom_hardening": limits.custom_hardening,
        }
        return features.get(feature, False)

    def reset_monthly_quota(self):
        """Reset monthly usage (called by cron/scheduler)."""
        self.seals_used_this_month = 0
        self.queries_used_this_month = 0
        logger.info(f"✓ Monthly quota reset for {self.creator_id} ({self.tier})")

    def get_monthly_cost_usd(self) -> float:
        """Get subscription cost for this month (regional adjusted)."""
        base = BASE_PRICING[self.tier]
        regional_multiplier = REGIONAL_PRICING.get(self.billing_region, 1.0)
        return base * regional_multiplier


@dataclass
class PlatformPartnerAgreement:
    """Platform partnership for integrations and revenue sharing."""
    platform_id: str
    platform_name: str
    tier: PlatformPartnerTier
    revenue_share_percent: float = 0.0  # For REVENUE_SHARE
    per_validation_cost_cents: float = 0.0  # For PER_VALIDATION (in cents)
    monthly_flat_fee: float = 0.0  # For FLAT_MONTHLY
    estimated_monthly_validations: int = 0
    integration_status: str = "pending"  # pending, active, paused, discontinued
    effective_date: datetime = field(default_factory=datetime.utcnow)
    contract_end_date: Optional[datetime] = None
    auto_renew: bool = True
    contact_email: str = ""
    api_key: Optional[str] = None
    webhook_url: Optional[str] = None
    custom_terms: Optional[Dict] = None

    def estimated_monthly_revenue(self) -> float:
        """Estimate monthly revenue from this partnership."""
        if self.tier == PlatformPartnerTier.REVENUE_SHARE:
            # Model: $0.50 per dispute resolved + % share
            return (self.estimated_monthly_validations * 0.50) * (self.revenue_share_percent / 100)
        elif self.tier == PlatformPartnerTier.PER_VALIDATION:
            return (self.estimated_monthly_validations * self.per_validation_cost_cents) / 100
        elif self.tier == PlatformPartnerTier.FLAT_MONTHLY:
            return self.monthly_flat_fee
        return 0.0

    def is_active(self) -> bool:
        """Check if partnership is currently active."""
        if self.integration_status != "active":
            return False
        if self.contract_end_date:
            return datetime.utcnow() < self.contract_end_date
        return True


class TierManagementService:
    """
    Manages creator subscriptions, platform partnerships, and usage quotas.
    
    This is the central system for enforcing tier limits, tracking usage,
    and coordinating with payment processors (Stripe).
    """

    def __init__(self):
        self.subscriptions: Dict[str, CreatorSubscription] = {}
        self.platform_agreements: Dict[str, PlatformPartnerAgreement] = {}

    # ========== Creator Subscription Management ==========

    def get_or_create_subscription(
        self, creator_id: str, tier: CreatorTier = CreatorTier.COMMUNITY, region: str = "US"
    ) -> CreatorSubscription:
        """Get existing or create new creator subscription."""
        if creator_id not in self.subscriptions:
            sub = CreatorSubscription(
                creator_id=creator_id,
                tier=tier,
                billing_region=region,
            )
            self.subscriptions[creator_id] = sub
            logger.info(f"✓ Created {tier} subscription for {creator_id} (region: {region})")
        return self.subscriptions[creator_id]

    def upgrade_tier(
        self, creator_id: str, new_tier: CreatorTier, stripe_customer_id: Optional[str] = None
    ) -> Dict:
        """Upgrade creator to higher tier."""
        sub = self.get_or_create_subscription(creator_id)
        old_tier = sub.tier
        sub.tier = new_tier
        sub.stripe_customer_id = stripe_customer_id

        if new_tier in (CreatorTier.PRO, CreatorTier.ENTERPRISE):
            sub.subscription_end = datetime.utcnow() + timedelta(days=30)

        logger.info(f"✓ Upgraded {creator_id} from {old_tier} to {new_tier}")

        return {
            "creator_id": creator_id,
            "old_tier": old_tier,
            "new_tier": new_tier,
            "limits": asdict(TIER_CONFIGS[new_tier]),
            "monthly_cost_usd": sub.get_monthly_cost_usd(),
            "effective_date": datetime.utcnow().isoformat(),
        }

    def record_seal(self, creator_id: str) -> bool:
        """Record seal operation. Return False if quota exceeded."""
        sub = self.get_or_create_subscription(creator_id)
        if not sub.can_seal():
            logger.warning(f"⚠️ {creator_id} exceeded seal quota ({sub.tier})")
            return False
        sub.seals_used_this_month += 1
        return True

    def record_query(self, creator_id: str) -> bool:
        """Record query operation. Return False if quota exceeded."""
        sub = self.get_or_create_subscription(creator_id)
        if not sub.can_query():
            logger.warning(f"⚠️ {creator_id} exceeded query quota ({sub.tier})")
            return False
        sub.queries_used_this_month += 1
        return True

    def get_usage_stats(self, creator_id: str) -> Dict:
        """Get creator's current usage statistics."""
        sub = self.get_or_create_subscription(creator_id)
        limits = TIER_CONFIGS[sub.tier]

        return {
            "creator_id": creator_id,
            "tier": sub.tier,
            "is_active": sub.is_active(),
            "seals": {
                "used": sub.seals_used_this_month,
                "limit": limits.max_seals_per_month,
                "remaining": limits.max_seals_per_month - sub.seals_used_this_month,
                "percent_used": (sub.seals_used_this_month / limits.max_seals_per_month * 100) if limits.max_seals_per_month > 0 else 0,
            },
            "queries": {
                "used": sub.queries_used_this_month,
                "limit": limits.max_queries_per_month,
                "remaining": limits.max_queries_per_month - sub.queries_used_this_month,
                "percent_used": (sub.queries_used_this_month / limits.max_queries_per_month * 100) if limits.max_queries_per_month > 0 else 0,
            },
            "features": {
                "ai_hardening": sub.has_feature("ai_hardening"),
                "ensemble_fingerprinting": sub.has_feature("ensemble"),
                "dual_markers": sub.has_feature("dual_markers"),
                "priority_support": sub.has_feature("priority_support"),
            },
        }

    # ========== Platform Partner Management ==========

    def add_platform_partner(
        self,
        platform_id: str,
        platform_name: str,
        tier: PlatformPartnerTier,
        **kwargs
    ) -> Dict:
        """Register new platform partner agreement."""
        agreement = PlatformPartnerAgreement(
            platform_id=platform_id,
            platform_name=platform_name,
            tier=tier,
            **kwargs
        )
        self.platform_agreements[platform_id] = agreement
        logger.info(f"✓ Platform partner registered: {platform_name} ({tier})")

        return {
            "platform_id": platform_id,
            "platform_name": platform_name,
            "tier": tier,
            "estimated_monthly_revenue": agreement.estimated_monthly_revenue(),
            "is_active": agreement.is_active(),
        }

    def get_platform_partner(self, platform_id: str) -> Optional[PlatformPartnerAgreement]:
        """Get platform partnership details."""
        return self.platform_agreements.get(platform_id)

    def update_partner_validations(self, platform_id: str, estimated_monthly: int):
        """Update estimated monthly validations for revenue forecasting."""
        if platform_id in self.platform_agreements:
            self.platform_agreements[platform_id].estimated_monthly_validations = estimated_monthly

    # ========== Financial Summary ==========

    def get_financial_summary(self) -> Dict:
        """Get comprehensive financial overview."""
        # Creator revenue
        pro_creators = [s for s in self.subscriptions.values() if s.tier == CreatorTier.PRO and s.is_active()]
        enterprise_creators = [s for s in self.subscriptions.values() if s.tier == CreatorTier.ENTERPRISE and s.is_active()]
        creator_revenue = sum(s.get_monthly_cost_usd() for s in pro_creators + enterprise_creators)

        # Platform revenue
        active_partners = [a for a in self.platform_agreements.values() if a.is_active()]
        platform_revenue = sum(a.estimated_monthly_revenue() for a in active_partners)

        # Total MRR
        total_mrr = creator_revenue + platform_revenue

        return {
            "monthly_recurring_revenue_usd": total_mrr,
            "creator_revenue": {
                "pro_subscriptions": len(pro_creators),
                "enterprise_subscriptions": len(enterprise_creators),
                "estimated_monthly_usd": creator_revenue,
            },
            "platform_partners": {
                "total_active": len(active_partners),
                "estimated_monthly_usd": platform_revenue,
                "by_partner": {
                    p.platform_name: {
                        "model": p.tier,
                        "monthly_revenue_usd": p.estimated_monthly_revenue(),
                        "status": p.integration_status,
                    }
                    for p in active_partners
                },
            },
            "forecast": {
                "3_month_mrr": total_mrr * 3,
                "annual_arr": total_mrr * 12,
            },
        }

    def get_region_breakdown(self) -> Dict:
        """Get subscription breakdown by region."""
        region_stats = {}
        for sub in self.subscriptions.values():
            region = sub.billing_region
            if region not in region_stats:
                region_stats[region] = {"total": 0, "pro": 0, "enterprise": 0}
            region_stats[region]["total"] += 1
            if sub.tier == CreatorTier.PRO:
                region_stats[region]["pro"] += 1
            elif sub.tier == CreatorTier.ENTERPRISE:
                region_stats[region]["enterprise"] += 1

        return region_stats


def get_tier_management_service() -> TierManagementService:
    """Singleton accessor for tier service."""
    if not hasattr(get_tier_management_service, "_instance"):
        get_tier_management_service._instance = TierManagementService()
    return get_tier_management_service._instance
