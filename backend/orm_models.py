"""
orm_models.py
-------------
SQLAlchemy ORM models for persistent storage.

Phase 5 adds: SavedScenario — stores any simulation result
              (SIP / Lumpsum vs SIP / Monte Carlo / Goal Planner)
              as JSON so the schema never needs altering when we add
              new fields to the calculation engine.
"""

import json
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String, Text

from database import Base


class SavedScenario(Base):
    """One saved simulation result, stored as two JSON blobs."""

    __tablename__ = "saved_scenarios"

    id            = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name          = Column(String(200), nullable=False)

    # 'sip' | 'lumpsum_vs_sip' | 'monte_carlo' | 'goal_planner'
    scenario_type = Column(String(50), nullable=False, index=True)

    # The original request parameters (so the user knows what was simulated)
    parameters    = Column(Text, nullable=False)

    # The full API response (allows re-displaying results without re-running)
    result        = Column(Text, nullable=False)

    created_at    = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        nullable=False,
    )

    # -----------------------------------------------------------------
    # Helper: convert to plain dict for Pydantic serialisation
    # -----------------------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "id":            self.id,
            "name":          self.name,
            "scenario_type": self.scenario_type,
            "parameters":    json.loads(self.parameters),
            "result":        json.loads(self.result),
            "created_at":    self.created_at.isoformat() if self.created_at else None,
        }
