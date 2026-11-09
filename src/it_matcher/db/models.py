from __future__ import annotations

from datetime import datetime
from enum import Enum as PythonEnum

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from it_matcher.db.base import Base
from it_matcher.db.enums import Language, Role


def _enum_values(enum_cls: type[PythonEnum]) -> list[str]:
    return [str(member.value) for member in enum_cls]


def _role_column(name: str) -> Enum:
    return Enum(
        Role,
        name=name,
        native_enum=False,
        length=20,
        values_callable=_enum_values,
        create_constraint=True,
    )


class User(Base):
    __tablename__ = "users"

    tg_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    username: Mapped[str | None] = mapped_column(String(64), index=True)
    name: Mapped[str | None] = mapped_column(String(100))
    language_code: Mapped[Language] = mapped_column(
        Enum(
            Language,
            native_enum=False,
            length=2,
            values_callable=_enum_values,
            create_constraint=True,
        ),
        default=Language.RU,
        server_default=Language.RU.value,
        nullable=False,
    )
    role: Mapped[Role | None] = mapped_column(
        _role_column("user_role"),
        index=True,
    )
    looking_for_role: Mapped[Role | None] = mapped_column(
        _role_column("user_looking_for_role"),
        index=True,
    )
    has_project: Mapped[bool | None] = mapped_column(Boolean, index=True)
    bio: Mapped[str | None] = mapped_column(Text)
    photo_file_id: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=true(),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    project: Mapped[Project | None] = relationship(
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.tg_id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    link: Mapped[str] = mapped_column(String(512), nullable=False)

    user: Mapped[User] = relationship(back_populates="project")


class Like(Base):
    __tablename__ = "likes"
    __table_args__ = (
        UniqueConstraint("user1_id", "user2_id", name="uq_likes_user1_user2"),
        CheckConstraint("user1_id <> user2_id", name="ck_likes_not_self"),
        Index("ix_likes_user2_id", "user2_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user1_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.tg_id", ondelete="CASCADE"),
        nullable=False,
    )
    user2_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.tg_id", ondelete="CASCADE"),
        nullable=False,
    )
    is_dismissed: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=false(),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class Match(Base):
    __tablename__ = "matches"
    __table_args__ = (
        UniqueConstraint("user1_id", "user2_id", name="uq_matches_user1_user2"),
        CheckConstraint("user1_id < user2_id", name="ck_matches_order"),
        Index("ix_matches_user1_id", "user1_id"),
        Index("ix_matches_user2_id", "user2_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user1_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.tg_id", ondelete="CASCADE"),
        nullable=False,
    )
    user2_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.tg_id", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class ViewedProfile(Base):
    __tablename__ = "viewed_profiles"
    __table_args__ = (
        UniqueConstraint(
            "viewer_id",
            "viewed_id",
            name="uq_viewed_profiles_viewer_viewed",
        ),
        CheckConstraint("viewer_id <> viewed_id", name="ck_viewed_profiles_not_self"),
        Index("ix_viewed_profiles_viewer_id", "viewer_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    viewer_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.tg_id", ondelete="CASCADE"),
        nullable=False,
    )
    viewed_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.tg_id", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


__all__ = ["Base", "Like", "Match", "Project", "User", "ViewedProfile"]
