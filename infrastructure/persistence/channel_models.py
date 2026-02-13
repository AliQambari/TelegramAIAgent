"""
Database models for channel forwarding schedules.
"""
from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime
import os

Base = declarative_base()

class ChannelSchedule(Base):
    """Model for scheduled channel message forwarding."""
    __tablename__ = 'channel_schedules'
    
    id = Column(Integer, primary_key=True)
    channel_name = Column(String, nullable=False)
    target_group = Column(String, nullable=False)
    fetch_time = Column(String, nullable=False)  # HH:MM format
    msg_limit = Column(Integer, default=5)
    keyword = Column(String, nullable=True)  # Optional, supports + separator
    last_msg_id = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

# Database setup
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
DB_PATH = os.path.join(PROJECT_ROOT, 'channel_schedules.db')
engine = create_engine(f'sqlite:///{DB_PATH}')
Base.metadata.create_all(engine)
SessionLocal = sessionmaker(bind=engine)

def get_db():
    """Get database session."""
    db = SessionLocal()
    try:
        return db
    except:
        db.close()
        raise
