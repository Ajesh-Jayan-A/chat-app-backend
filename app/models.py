from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    Index,
    desc,
    Boolean
)

from sqlalchemy.sql import func

from sqlalchemy.orm import relationship

from .database import Base


# -----------------------------
# Users
# -----------------------------

class User(Base):

    __tablename__ = "users"

    id = Column(
        Integer,
        primary_key=True
    )

    username = Column(
        String(50),
        unique=True,
        nullable=False
    )

    email = Column(
        String(100),
        unique=True,
        nullable=False
    )

    password_hash = Column(
        Text,
        nullable=False
    )

    created_at = Column(
        DateTime,
        server_default=func.now()
    )

    # -------------------------
    # Relationships
    # -------------------------

    messages = relationship(
    "Message",
    back_populates="sender",
    passive_deletes=True
)

    chat_memberships = relationship(
    "ChatMember",
    back_populates="user",
    cascade="all, delete-orphan",
    passive_deletes=True
)


# -----------------------------
# Chats
# -----------------------------

class Chat(Base):

    __tablename__ = "chats"

    id = Column(
        Integer,
        primary_key=True
    )

    created_at = Column(
        DateTime,
        server_default=func.now()
    )

    # -------------------------
    # Relationships
    # -------------------------

    members = relationship(
    "ChatMember",
    back_populates="chat",
    cascade="all, delete-orphan",
    passive_deletes=True
)

    messages = relationship(
        "Message",
        back_populates="chat"
    )

# -----------------------------
# Chat Members
# -----------------------------

class ChatMember(Base):

    __tablename__ = "chat_members"

    __table_args__ = (
        Index(
            "ix_chat_members_user_id",
            "user_id"
        ),
    )

    chat_id = Column(
        Integer,
        ForeignKey(
            "chats.id",
            ondelete="CASCADE"
        ),
        primary_key=True
    )

    user_id = Column(
        Integer,
        ForeignKey(
            "users.id",
            ondelete="CASCADE"
        ),
        primary_key=True
    )

    chat = relationship(
        "Chat",
        back_populates="members"
    )

    user = relationship(
        "User",
        back_populates="chat_memberships"
    )


# -----------------------------
# Messages
# -----------------------------

class Message(Base):

    __tablename__ = "messages"

    __table_args__ = (
        Index(
            "ix_messages_chat_created",
            "chat_id",
            desc("created_at")
        ),
    )

    id = Column(
        Integer,
        primary_key=True
    )

    chat_id = Column(
        Integer,
        ForeignKey(
            "chats.id",
            ondelete="CASCADE"
        ),
        nullable=False
    )

    sender_id = Column(
    Integer,
    ForeignKey(
        "users.id",
        ondelete="SET NULL"
    ),
    nullable=True
)

    # Text message content
    message = Column(
        Text,
        nullable=True
    )

    # text / image / video / file
    message_type = Column(
        String(20),
        nullable=False,
        default="text"
    )

    # Google Drive file ID
    file_id = Column(
        String(255),
        nullable=True
    )

    # Original file name
    file_name = Column(
        String(255),
        nullable=True
    )

    # File size in bytes
    file_size = Column(
        Integer,
        nullable=True
    )

    # MIME type, e.g. image/jpeg
    mime_type = Column(
        String(100),
        nullable=True
    )

    created_at = Column(
        DateTime,
        server_default=func.now()
    )

    sender = relationship(
        "User",
        back_populates="messages"
    )

    chat = relationship(
        "Chat",
        back_populates="messages"
    )

class PasswordResetToken(Base):

    __tablename__ = "password_reset_tokens"

    id = Column(
        Integer,
        primary_key=True
    )

    user_id = Column(
        Integer,
        ForeignKey(
            "users.id",
            ondelete="CASCADE"
        ),
        nullable=False
    )

    token = Column(
        Text,
        unique=True,
        nullable=False
    )

    expires_at = Column(
        DateTime,
        nullable=False
    )

    used = Column(
        Boolean,
        default=False,
        nullable=False
    )

    created_at = Column(
        DateTime,
        server_default=func.now()
    )

class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id = Column(
        Integer,
        primary_key=True
    )

    user_id = Column(
        Integer,
        ForeignKey(
            "users.id",
            ondelete="CASCADE"
        ),
        nullable=False
    )

    token = Column(
        Text,
        unique=True,
        nullable=False
    )

    expires_at = Column(
        DateTime,
        nullable=False
    )

    revoked = Column(
        Boolean,
        default=False,
        nullable=False
    )

    created_at = Column(
        DateTime,
        server_default=func.now()
    )
