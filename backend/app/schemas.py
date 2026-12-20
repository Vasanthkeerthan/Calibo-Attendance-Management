from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, EmailStr, Field


# --- Auth & Users ---
class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=2, description="Email or username")
    password: str = Field(..., min_length=4)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserProfile"


class UserProfile(BaseModel):
    id: int
    username: str
    email: str
    role: Literal["admin", "trainer", "learner"]
    is_active: bool
    full_name: str
    mobile: str | None = None
    code: str | None = None
    trainer_id: int | None = None
    learner_id: int | None = None
    active_batch_id: int | None = None
    active_batch_name: str | None = None
    course_name: str | None = None


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=4)
    new_password: str = Field(..., min_length=6)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=6)
    new_password: str = Field(..., min_length=6)


# --- Batches ---
class BatchCreate(BaseModel):
    batch_name: str = Field(..., min_length=2, max_length=150)
    course_name: str = Field(..., min_length=2, max_length=150)
    start_date: date
    end_date: date
    status: Literal["Active", "Completed", "Inactive"] = "Active"


class BatchUpdate(BaseModel):
    batch_name: str | None = None
    course_name: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    status: Literal["Active", "Completed", "Inactive"] | None = None


class BatchOut(BaseModel):
    id: int
    batch_code: str
    batch_name: str
    course_name: str
    start_date: date
    end_date: date
    status: str
    learner_count: int = 0
    trainers: list[dict] = []


# --- Trainers ---
class TrainerCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    username: str | None = None
    mobile: str = Field(..., min_length=7, max_length=25)
    password: str = Field(..., min_length=6)
    batch_ids: list[int] = []


class TrainerUpdate(BaseModel):
    full_name: str | None = None
    email: EmailStr | None = None
    mobile: str | None = None
    status: Literal["Active", "Inactive"] | None = None


class AssignBatchesRequest(BaseModel):
    batch_ids: list[int]


# --- Learners ---
class LearnerCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    username: str | None = None
    mobile: str = Field(..., min_length=7, max_length=25)
    password: str = Field(..., min_length=6)
    joining_date: date
    batch_id: int | None = None


class LearnerUpdate(BaseModel):
    full_name: str | None = None
    email: EmailStr | None = None
    mobile: str | None = None
    joining_date: date | None = None
    status: Literal["Active", "Inactive"] | None = None


class TransferBatchRequest(BaseModel):
    batch_id: int
    assigned_date: date | None = None


# --- Holidays & Settings ---
class HolidayCreate(BaseModel):
    holiday_date: date
    title: str = Field(..., min_length=2, max_length=150)
    description: str | None = None


class SettingsUpdate(BaseModel):
    trainer_can_approve_leave: bool | None = None
    trainer_correction_window_days: int | None = Field(default=None, ge=0, le=365)
    allow_past_date_leave: bool | None = None
    allow_multiple_trainers_per_batch: bool | None = None


# --- Attendance ---
class AttendanceMarkItem(BaseModel):
    learner_id: int
    status: Literal["Present", "Absent", "Late", "On Leave"]
    remarks: str | None = Field(default=None, max_length=500)


class AttendanceMarkBatchRequest(BaseModel):
    batch_id: int
    attendance_date: date
    records: list[AttendanceMarkItem]


class AttendanceCorrectionRequest(BaseModel):
    status: Literal["Present", "Absent", "Late", "On Leave"]
    reason: str = Field(..., min_length=3, max_length=500)


# --- Leaves ---
class LeaveDecisionRequest(BaseModel):
    action: Literal["Approved", "Rejected"]
    remarks: str | None = None
