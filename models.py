from sqlalchemy import Column, Integer, String, Numeric, Text, DateTime, ForeignKey
from sqlalchemy.sql import func
from database import Base


class Order(Base):
    __tablename__ = "orders"
    id          = Column(Integer, primary_key=True, index=True)
    external_id = Column(String, unique=True, index=True)
    platform    = Column(String)            # "shopify" | "stripe"
    total       = Column(Numeric(10, 2))
    status      = Column(String, default="pending")
    source_sin  = Column(String)            # which sin module triggered this
    created_at  = Column(DateTime, server_default=func.now())


class Transaction(Base):
    __tablename__ = "transactions"
    id        = Column(Integer, primary_key=True, index=True)
    provider  = Column(String)              # "stripe" | "shopify"
    gross     = Column(Numeric(10, 2))
    fees      = Column(Numeric(10, 2), default=0)
    net       = Column(Numeric(10, 2))
    reference = Column(String)
    created_at = Column(DateTime, server_default=func.now())


class WebhookEvent(Base):
    """Dedup ledger — one row per delivered webhook event.

    Added Nov 13, 2026: Stripe and Shopify both retry deliveries, and
    without this table a retried webhook double-counts revenue (the
    idempotency gap flagged in PIPELINE_EXTRACT_EXPANDED.md).
    event_id is unique per provider, so a second delivery of the same
    event is detected before any Order/Transaction is written.
    """
    __tablename__ = "webhook_events"
    id         = Column(Integer, primary_key=True, index=True)
    provider   = Column(String, index=True)     # "stripe" | "shopify"
    event_id   = Column(String, unique=True, index=True)
    event_type = Column(String)
    created_at = Column(DateTime, server_default=func.now())


class Lead(Base):
    """LUST module — tracks marketing attraction events"""
    __tablename__ = "leads"
    id         = Column(Integer, primary_key=True, index=True)
    source     = Column(String)             # "instagram" | "tiktok" | "email" etc
    campaign   = Column(String)
    email      = Column(String)
    status     = Column(String, default="cold")  # cold | warm | converted
    created_at = Column(DateTime, server_default=func.now())


class CompetitorSignal(Base):
    """ENVY module — competitor intelligence"""
    __tablename__ = "competitor_signals"
    id         = Column(Integer, primary_key=True, index=True)
    competitor = Column(String)
    signal     = Column(Text)               # price drop, new product, ad found
    source     = Column(String)
    created_at = Column(DateTime, server_default=func.now())


class AutomationLog(Base):
    """SLOTH module — passive automation events"""
    __tablename__ = "automation_logs"
    id         = Column(Integer, primary_key=True, index=True)
    trigger    = Column(String)             # what fired it
    action     = Column(String)             # what it did
    result     = Column(Text)
    created_at = Column(DateTime, server_default=func.now())


class CommandLog(Base):
    """Audit trail for every /cmd call"""
    __tablename__ = "command_logs"
    id         = Column(Integer, primary_key=True, index=True)
    command    = Column(String)
    params     = Column(Text)
    result     = Column(Text)
    created_at = Column(DateTime, server_default=func.now())
