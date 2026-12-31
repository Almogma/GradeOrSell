"""Import every model, so that metadata is complete for migrations and relationships."""

from gradeorsell.core.db import Base
from gradeorsell.modules.assistant.models import AssistantQuestion
from gradeorsell.modules.audit.models import AuditLog
from gradeorsell.modules.buying.models import MarketCard, MarketOffer, MarketSet
from gradeorsell.modules.catalog.models import CardDefinition, CardSet, CardVariant, Game
from gradeorsell.modules.collections.models import Collection
from gradeorsell.modules.currencies.models import ExchangeRate
from gradeorsell.modules.daily_summary.models import DailySummary
from gradeorsell.modules.graded_sales.models import PopulationDay, SaleChoice, SaleLink, SetList
from gradeorsell.modules.grading.models import GradingCosts, GradingScenario
from gradeorsell.modules.identity.models import (
    User,
    UserPreferences,
    UserSession,
    Workspace,
    WorkspaceMember,
)
from gradeorsell.modules.importing.models import ImportJob, ImportRow, SaleImport
from gradeorsell.modules.inspection.models import AssessedSide, CardImage, ConditionAssessment
from gradeorsell.modules.intelligence.models import (
    MarketHeat,
    MarketRanking,
    MarketRecord,
    MarketSignal,
)
from gradeorsell.modules.inventory.models import CardAcquisition, OwnedCard
from gradeorsell.modules.market_sales.models import MarketSale, MarketSaleSearch
from gradeorsell.modules.messaging.models import Destination
from gradeorsell.modules.notifications.models import Alert, AlertPreferences
from gradeorsell.modules.plans.models import Plan
from gradeorsell.modules.price_updates.models import UpdatePlan
from gradeorsell.modules.pricing.models import (
    DismissedSale,
    GradedMedian,
    PriceChoice,
    PriceMatch,
    PriceOffer,
    PriceProduct,
    PriceSnapshot,
    Sale,
)
from gradeorsell.modules.purchases.models import Purchase, PurchaseShare
from gradeorsell.modules.recommendations.models import PastAdvice, PriceCheck
from gradeorsell.modules.saved_filters.models import SavedFilter
from gradeorsell.modules.selling.models import CardDisposal
from gradeorsell.modules.submissions.models import Submission, SubmissionItem
from gradeorsell.modules.system.models import JobRun
from gradeorsell.modules.watchlist.models import Watch

__all__ = [
    "Alert",
    "AlertPreferences",
    "AssessedSide",
    "AssistantQuestion",
    "AuditLog",
    "Base",
    "CardAcquisition",
    "CardDefinition",
    "CardDisposal",
    "CardImage",
    "CardSet",
    "CardVariant",
    "Collection",
    "ConditionAssessment",
    "DailySummary",
    "Destination",
    "DismissedSale",
    "ExchangeRate",
    "Game",
    "GradedMedian",
    "GradingCosts",
    "GradingScenario",
    "ImportJob",
    "ImportRow",
    "JobRun",
    "MarketCard",
    "MarketHeat",
    "MarketOffer",
    "MarketRanking",
    "MarketRecord",
    "MarketSale",
    "MarketSaleSearch",
    "MarketSet",
    "MarketSignal",
    "OwnedCard",
    "PastAdvice",
    "Plan",
    "PopulationDay",
    "PriceCheck",
    "PriceChoice",
    "PriceMatch",
    "PriceOffer",
    "PriceProduct",
    "PriceSnapshot",
    "Purchase",
    "PurchaseShare",
    "Sale",
    "SaleChoice",
    "SaleImport",
    "SaleLink",
    "SavedFilter",
    "SetList",
    "Submission",
    "SubmissionItem",
    "UpdatePlan",
    "User",
    "UserPreferences",
    "UserSession",
    "Watch",
    "Workspace",
    "WorkspaceMember",
]
