from sqlalchemy import Column, Integer, String, Float, DateTime
from database import Base
from datetime import datetime

class Inventory(Base):
    __tablename__ = "inventory"
    id = Column(Integer, primary_key=True, index=True)
    item_name = Column(String, unique=True, index=True)
    quantity = Column(Integer)
    daily_usage_rate = Column(Float, default=5.0) # Dummy default for simulation
    restock_threshold = Column(Integer, default=10)

class Finance(Base):
    __tablename__ = "finance"
    id = Column(Integer, primary_key=True, index=True)
    category = Column(String)  # e.g., "Cash", "Pending"
    amount = Column(Float)
    
class ActivityLog(Base):
    __tablename__ = "logs"
    id = Column(Integer, primary_key=True, index=True)
    message = Column(String)
    timestamp = Column(DateTime, default=datetime.utcnow)
    type = Column(String) # "RISK", "ACTION", "INFO"