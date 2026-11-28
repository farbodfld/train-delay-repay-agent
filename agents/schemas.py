"""Pydantic models shared by the agents and the backend."""
from typing import List, Optional

from pydantic import BaseModel, Field


class UserProfile(BaseModel):
    title: str = "Mx"
    full_name: str
    email: str
    phone: Optional[str] = None
    postcode: str
    address_line1: str
    city: str
    country: str = "United Kingdom"
    compensation_preference: str = "Rail travel voucher (never bank details)"


class Journey(BaseModel):
    id: str
    operator: str = "Greater Anglia"
    origin: str
    destination: str
    origin_crs: str = Field(default="COL", description="3-letter station code")
    destination_crs: str = Field(default="LST", description="3-letter station code")
    date: str = Field(description="YYYY-MM-DD")
    scheduled_departure: str = Field(description="HH:MM, 24h")
    scheduled_arrival: Optional[str] = None
    ticket_type: str = "Anytime Day Single"
    ticket_format: str = "Mobile e-ticket"
    ticket_reference: str
    ticket_price_gbp: float
    payment_method: str = "Debit/credit card"
    note: Optional[str] = None
    ticket_image: Optional[str] = Field(default=None, description="Path of the e-ticket screenshot, under demo/")


class DelayCheck(BaseModel):
    """Answer of the delay-detection agent."""

    train_found: bool
    origin: str
    destination: str
    scheduled_departure: str
    scheduled_arrival: str
    actual_arrival: Optional[str] = None
    delay_minutes: int = 0
    cancelled: bool = False
    source_url: Optional[str] = None


class ClaimFormResult(BaseModel):
    """Answer of the form-filling agent. It never submits."""

    fields_filled: List[str] = Field(description="Names of the form fields the agent filled")
    compensation_method: Optional[str] = None
    current_step: str = Field(description="Name of the form step the agent stopped on")
    ready_to_submit: bool = Field(description="True only if every step is done and only Submit (and any captcha) is left")
    blocker: Optional[str] = Field(default=None, description="Why the agent could not finish, if it could not")
    left_for_user: List[str] = Field(default_factory=list, description="Things the user must do themselves (captcha, bank details, Submit)")
