from typing import Literal

from pydantic import Field, field_validator

from cyberlab.domain.auth.models import ContractModel, UserView


class UserCreateRequest(ContractModel):
    username: str = Field(min_length=1, max_length=15, pattern=r"^[0-9]{1,15}$")
    display_name: str = Field(min_length=1, max_length=64)
    role: Literal["student", "teacher", "admin"]
    student_no: str | None = Field(default=None, min_length=1, max_length=32)
    email: str | None = Field(default=None, min_length=1, max_length=128)
    initial_password: str | None = Field(default=None, min_length=8, max_length=128, repr=False)

    @field_validator("display_name", "student_no", "email")
    @classmethod
    def reject_nul(cls, value: str | None) -> str | None:
        if value is not None and "\0" in value:
            raise ValueError("Invalid text")
        return value


class UserCreatedResponse(ContractModel):
    user: UserView
    initial_password: str | None = Field(repr=False)


class UserPatchRequest(ContractModel):
    # Missing non-nullable attributes are ignored by model_dump(exclude_unset=True).
    display_name: str = Field(default_factory=lambda: None, min_length=1, max_length=64)
    role: Literal["student", "teacher", "admin"] = Field(default_factory=lambda: None)
    status: Literal["active", "disabled"] = Field(default_factory=lambda: None)
    student_no: str | None = Field(default=None, min_length=1, max_length=32)
    email: str | None = Field(default=None, min_length=1, max_length=128)

    @field_validator("display_name", "student_no", "email")
    @classmethod
    def reject_nul(cls, value: str | None) -> str | None:
        return UserCreateRequest.reject_nul(value)
