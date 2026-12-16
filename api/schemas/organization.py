# api/schemas/organization.py
from pydantic import BaseModel, EmailStr, Field
from datetime import datetime

class OrgSignupRequest(BaseModel):
    email: EmailStr
    name: str
    rag_type: str

class VerifyOTPRequest(BaseModel):
    email: EmailStr
    otp: int

class CreateOrganizationRequest(BaseModel):
    email: EmailStr
    org_name: str   # Organization name (global)
    name: str
    schema_name: str | None = None  # ignored: the server generates it
    subdomain: str = Field(..., pattern=r"^[A-Za-z0-9][A-Za-z0-9-]{1,40}$")
    otp: int
    password: str
    status: str = "ACTIVE"
    rag_type: str = "BASIC"

class OrganizationOut(BaseModel):
    id: str
    email: str
    name: str
    schema_name: str
    subdomain: str
    created_at: datetime
    updated_at: datetime
    status: str
    rag_type: str
    
    class Config:
        from_attributes = True