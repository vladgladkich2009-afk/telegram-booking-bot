import uuid
from datetime import datetime
from sqlalchemy import (
    Column, String, Boolean, Integer, BigInteger, Text, 
    DateTime, ForeignKey, Enum, JSON
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base

# --- Enums (Перечисления) ---

class BookingStatus(str, enum.Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

class NotificationType(str, enum.Enum):
    CONFIRMATION = "confirmation"
    REMINDER_24H = "reminder_24h"
    REMINDER_1H = "reminder_1h"
    CANCELLATION = "cancellation"

class NotificationStatus(str, enum.Enum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"

# --- Модели ---

class Employee(Base):
    __tablename__ = "employees"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=False)
    telegram_id = Column(BigInteger, unique=True, nullable=True) # Для уведомлений мастеру
    working_hours = Column(JSONB, nullable=True) # Пример: {"mon": {"start": "09:00", "end": "18:00"}}
    is_active = Column(Boolean, default=True)

    # Связи
    bookings = relationship("Booking", back_populates="employee")

class Service(Base):
    __tablename__ = "services"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=False)
    duration_minutes = Column(Integer, nullable=False)
    price = Column(Integer, nullable=False) # Храним в копейках/центах или просто целых числах
    description = Column(Text, nullable=True)

    bookings = relationship("Booking", back_populates="service")

class Client(Base):
    __tablename__ = "clients"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    telegram_user_id = Column(BigInteger, unique=True, nullable=False)
    name = Column(String(100), nullable=True)
    phone = Column(String(20), nullable=True)
    notes = Column(Text, nullable=True)
    is_blacklisted = Column(Boolean, default=False)

    bookings = relationship("Booking", back_populates="client")

class Booking(Base):
    __tablename__ = "bookings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    client_id = Column(UUID(as_uuid=True), ForeignKey("clients.id"), nullable=False)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False)
    service_id = Column(UUID(as_uuid=True), ForeignKey("services.id"), nullable=False)
    
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    status = Column(Enum(BookingStatus), default=BookingStatus.PENDING)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Связи
    client = relationship("Client", back_populates="bookings")
    employee = relationship("Employee", back_populates="bookings")
    service = relationship("Service", back_populates="bookings")
    notifications = relationship("Notification", back_populates="booking")

class Notification(Base):
    __tablename__ = "notifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    booking_id = Column(UUID(as_uuid=True), ForeignKey("bookings.id"), nullable=False)
    type = Column(Enum(NotificationType), nullable=False)
    sent_at = Column(DateTime, nullable=True)
    status = Column(Enum(NotificationStatus), default=NotificationStatus.PENDING)

    booking = relationship("Booking", back_populates="notifications")