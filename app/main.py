from datetime import datetime, timedelta, timezone
import os
import secrets
from dotenv import load_dotenv
import logging
import tempfile
import os

from .drive import upload_file,download_file,delete_file
from .media import validate_file

from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from slowapi import _rate_limit_exceeded_handler

from contextlib import asynccontextmanager

from .scheduler import start_scheduler, stop_scheduler

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
    Query,
    Path,
    Request,
    UploadFile,
    File,
    Form
)
from fastapi.responses import JSONResponse, FileResponse, StreamingResponse

from fastapi.middleware.cors import CORSMiddleware

from fastapi.security import (
    OAuth2PasswordBearer,
    OAuth2PasswordRequestForm
)

from sqlalchemy.orm import joinedload,aliased
from sqlalchemy.orm import Session
from sqlalchemy import text

from passlib.context import CryptContext
from jose import jwt, JWTError

from .database import engine, get_db

from .models import (
    User,
    Chat,
    ChatMember,
    Message,
    PasswordResetToken,
    RefreshToken
)

from .schemas import (
    UserCreate,
    UserResponse,
    LoginRequest,
    TokenResponse,
    ChatCreate,
    ChatResponse,
    ChatListResponse,
    MessageCreate,
    MessageResponse,
    UserSearchResponse,
    MessageUpdate,
    RefreshTokenRequest,
    PasswordResetRequest,
    PasswordResetConfirm,
    UsernameUpdate,
    DeleteAccountRequest,
)

logging.basicConfig(
    level=logging.INFO
)

logger = logging.getLogger(__name__)




# ============================================================
# FASTAPI
# ============================================================

limiter = Limiter(
    key_func=get_remote_address
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    start_scheduler()

    yield

    stop_scheduler()

app = FastAPI(title="Chat App", lifespan=lifespan)


app.state.limiter = limiter

app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://chat-app-frontend-jet-phi.vercel.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(
    request: Request,
    exc: Exception
):

    logger.exception(
        "Unhandled exception: %s %s",
        request.method,
        request.url.path
    )

    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error"
        }
    )


# ============================================================
# PASSWORD HASHING
# ============================================================

pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto"
)


# ============================================================
# JWT CONFIGURATION
# ============================================================

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")

ALGORITHM = "HS256"

ACCESS_TOKEN_EXPIRE_MINUTES = 60


oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="login"
)


# ============================================================
# WEBSOCKET CONNECTION MANAGER
# ============================================================

class ConnectionManager:

    def __init__(self):

        self.active_connections = {}


    async def connect(self,
    chat_id: int,
    websocket: WebSocket,
    user_id: int,
    username: str):

        await websocket.accept()
        if chat_id not in self.active_connections:
            self.active_connections[chat_id] = []
            # Tell the NEW user about users
            # # who are already connected
        for connection in self.active_connections[chat_id]:
            await websocket.send_json({
            "type": "status",
            "user_id": connection["user_id"],
            "username": connection["username"],
            "online": True
        })
        # Add the new user
        self.active_connections[chat_id].append({

        "websocket": websocket,

        "user_id": user_id,

        "username": username

    })


    def disconnect(
    self,
    chat_id: int,
    websocket: WebSocket):
        if chat_id not in self.active_connections:
            return
        self.active_connections[chat_id] = [

        connection

        for connection in self.active_connections[chat_id]

        if connection["websocket"] != websocket
        ]
        if len(self.active_connections[chat_id]) == 0:
            del self.active_connections[chat_id]


    async def broadcast(
    self,
    chat_id: int,
    message: dict,
    sender_websocket: WebSocket | None = None):
        if chat_id not in self.active_connections:
            return
        disconnected = []
        for connection in self.active_connections[chat_id]:
            websocket = connection["websocket"]
            if (
            sender_websocket is not None
            and websocket == sender_websocket):
                continue
            try:
                await websocket.send_json(
                message
            )
            except Exception:
                disconnected.append(
                websocket
            )
        for websocket in disconnected:
            self.disconnect(
            chat_id,
            websocket
        )

    async def send_status(
            self,
            chat_id: int,
    user_id: int,
    username: str,
    online: bool,
    exclude_websocket: WebSocket | None = None
    ):
        if chat_id not in self.active_connections:
            return
        status_message = {
        "type": "status",
        "user_id": user_id,
        "username": username,
        "online": online
    }
        disconnected = []
        for connection in self.active_connections[chat_id]:
            websocket = connection["websocket"]
            if (exclude_websocket is not None
            and websocket == exclude_websocket
            ):
                continue
            try:
                await websocket.send_json(
                status_message
                )
            except Exception:
                disconnected.append(websocket)
        for websocket in disconnected:
            self.disconnect(
            chat_id,
            websocket
        )

manager = ConnectionManager()


# ============================================================
# CREATE JWT
# ============================================================

def create_access_token(
    user_id: int
):

    expire = datetime.now(
        timezone.utc
    ) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": str(user_id),
        "exp": expire,
        "type": "access"
    }

    token = jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )

    return token

def create_refresh_token(
    user_id: int,
    db: Session
):

    expire = datetime.utcnow() + timedelta(
        days=7
    )

    payload = {
        "sub": str(user_id),
        "exp": expire,
        "type": "refresh"
    }

    token = jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )

    refresh_token = RefreshToken(
        user_id=user_id,
        token=token,
        expires_at=expire,
        revoked=False
    )

    db.add(refresh_token)

    db.commit()

    return token


# ============================================================
# GET CURRENT USER FROM JWT
# ============================================================

def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):

    try:

        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        user_id = payload.get("sub")

        if user_id is None:

            raise HTTPException(
                status_code=401,
                detail="Invalid token"
            )

    except JWTError:

        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )

    try:

        user_id = int(user_id)

    except ValueError:

        raise HTTPException(
            status_code=401,
            detail="Invalid token"
        )

    user = db.query(User).filter(
        User.id == user_id
    ).first()

    if user is None:

        raise HTTPException(
            status_code=401,
            detail="User not found"
        )

    return user


# ============================================================
# HOME
# ============================================================

@app.get("/")
def home():

    return {
        "message": "Chat server is running"
    }


# ============================================================
# TEST DATABASE
# ============================================================

@app.get("/test-db")
def test_database():

    with engine.connect() as connection:

        result = connection.execute(
            text("SELECT 1")
        )

        return {
            "database": result.scalar()
        }


# ============================================================
# REGISTER
# ============================================================

@app.post(
    "/register",
    response_model=UserResponse
)
@limiter.limit("3/minute")
def register(
    request: Request,
    user: UserCreate,
    db: Session = Depends(get_db)
):

    existing_username = db.query(User).filter(
    User.username == user.username
).first()
    if existing_username:
        raise HTTPException(
        status_code=400,
        detail="Username already exists"
    )
    existing_email = db.query(User).filter(
        User.email == user.email
    ).first()
    if existing_email:
        raise HTTPException(
        status_code=400,
        detail="Email already exists"
    )

    hashed_password = pwd_context.hash(
        user.password
    )

    new_user = User(
        username=user.username,
        email=user.email,
        password_hash=hashed_password
    )

    db.add(new_user)

    db.commit()

    db.refresh(new_user)

    return new_user


# ============================================================
# LOGIN
# ============================================================

@app.post(
    "/login",
    response_model=TokenResponse
)
@limiter.limit("5/minute")
def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):

    existing_user = db.query(User).filter(
        User.username == form_data.username
    ).first()

    if not existing_user:

        raise HTTPException(
            status_code=401,
            detail="Invalid username or password"
        )

    password_correct = pwd_context.verify(
        form_data.password,
        existing_user.password_hash
    )

    if not password_correct:

        raise HTTPException(
            status_code=401,
            detail="Invalid username or password"
        )

    access_token = create_access_token(
        existing_user.id
    )
    refresh_token = create_refresh_token(
        existing_user.id,
        db
    )

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }


# ============================================================
# CURRENT USER
# ============================================================

@app.get(
    "/me",
    response_model=UserResponse
)
def get_me(
    current_user: User = Depends(get_current_user)
):

    return current_user


# ============================================================
# CREATE 1-TO-1 CHAT
# ============================================================

@app.post(
    "/chats",
    response_model=ChatResponse
)
def create_chat(
    chat_data: ChatCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    # Prevent chatting with yourself

    if chat_data.user_id == current_user.id:

        raise HTTPException(
            status_code=400,
            detail="You cannot create a chat with yourself"
        )


    # Check whether the other user exists

    other_user = db.query(User).filter(
        User.id == chat_data.user_id
    ).first()

    if other_user is None:

        raise HTTPException(
            status_code=404,
            detail="User not found"
        )


    # Find chats that belong to current user

    current_user_chats = db.query(
        ChatMember.chat_id
    ).filter(
        ChatMember.user_id == current_user.id
    ).subquery()


    # Check whether a chat already exists
    # between these two users

    existing_chat = db.query(
        ChatMember
    ).filter(
        ChatMember.chat_id.in_(
            current_user_chats
        ),
        ChatMember.user_id == chat_data.user_id
    ).first()


    if existing_chat:

        return db.query(Chat).filter(
            Chat.id == existing_chat.chat_id
        ).first()


    # Create new chat

    new_chat = Chat()

    db.add(new_chat)

    db.flush()


    # Add current user

    db.add(
        ChatMember(
            chat_id=new_chat.id,
            user_id=current_user.id
        )
    )


    # Add other user

    db.add(
        ChatMember(
            chat_id=new_chat.id,
            user_id=chat_data.user_id
        )
    )


    # Commit everything once

    db.commit()

    db.refresh(new_chat)

    return new_chat


# ============================================================
# GET ALL CHATS OF CURRENT USER
# ============================================================
@app.get(
    "/chats",
    response_model=list[ChatListResponse]
)
def get_chats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    other_member = aliased(ChatMember)

    chats = (
        db.query(
            ChatMember.chat_id,
            User.id.label("user_id"),
            User.username
        )
        .join(
            other_member,
            other_member.chat_id == ChatMember.chat_id
        )
        .join(
            User,
            User.id == other_member.user_id
        )
        .filter(
            ChatMember.user_id == current_user.id,
            other_member.user_id != current_user.id
        )
        .all()
    )

    return [
        {
            "chat_id": chat_id,
            "user_id": user_id,
            "username": username
        }
        for chat_id, user_id, username in chats
    ]



# ============================================================
# SEND MESSAGE USING HTTP
# ============================================================


@app.post(
    "/chats/{chat_id}/messages",
    response_model=MessageResponse
)
async def send_message(
    chat_id: int = Path(..., ge=1),
    message: str | None = Form(None),
    file: UploadFile | None = File(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    # Check membership
    membership = db.query(
        ChatMember
    ).filter(
        ChatMember.chat_id == chat_id,
        ChatMember.user_id == current_user.id
    ).first()

    if membership is None:
        raise HTTPException(
            status_code=403,
            detail="You are not a member of this chat"
        )

    if message is not None:
        message = message.strip()
    if not message:
        message = None
    if message is None and file is None:
        raise HTTPException(
        status_code=400,
        detail="Message or file is required"
    )

    # Default message values
    message_type = "text"
    file_id = None
    file_name = None
    file_size = None
    mime_type = None
    temp_file_path = None
    uploaded_drive_file_id = None

    try:

        # --------------------------------------------------
        # FILE MESSAGE
        # --------------------------------------------------

        if file is not None:

            # Read file
            file_content = await file.read()

            file_size = len(file_content)

            # Validate file
            try:
                validate_file(
                    file.filename,
                    file_size
                )
            except ValueError as e:
                raise HTTPException(
                    status_code=400,
                    detail=str(e)
                )

            # File metadata
            file_name = file.filename
            mime_type = file.content_type or "application/octet-stream"
            message_type = "file"

            # Create temporary file
            with tempfile.NamedTemporaryFile(
                delete=False
            ) as temp_file:

                temp_file.write(file_content)
                temp_file_path = temp_file.name

            # Upload to Google Drive
            uploaded_file = upload_file(
                temp_file_path,
                file_name,
                mime_type
            )

            file_id = uploaded_file["id"]
            uploaded_drive_file_id = file_id

        # --------------------------------------------------
        # CREATE DATABASE MESSAGE
        # --------------------------------------------------

        new_message = Message(
            chat_id=chat_id,
            sender_id=current_user.id,
            message=message,
            message_type=message_type,
            file_id=file_id,
            file_name=file_name,
            file_size=file_size,
            mime_type=mime_type
        )
        db.add(new_message)
        try:
            db.commit()
            db.refresh(new_message)
        except Exception:
            db.rollback()
            if uploaded_drive_file_id:
                try:
                    delete_file(uploaded_drive_file_id)
                except Exception:
                    logger.exception(
                        "Failed to delete orphaned Drive file: %s",
                        uploaded_drive_file_id
                    )
            logger.exception("Failed to save message")
            raise HTTPException(
                status_code=500,
                detail="Failed to save message"
            )


        message_data = {
    "id": new_message.id,
    "chat_id": new_message.chat_id,
    "sender_id": new_message.sender_id,
    "sender_username": current_user.username,
    "message": new_message.message,
    "message_type": new_message.message_type,
    "file_id": new_message.file_id,
    "file_name": new_message.file_name,
    "file_size": new_message.file_size,
    "mime_type": new_message.mime_type,
    "created_at": new_message.created_at.isoformat()
}
        await manager.broadcast(chat_id, message_data)
        return {
            "id": new_message.id,
            "chat_id": new_message.chat_id,
            "sender_id": new_message.sender_id,
            "sender_username": current_user.username,
            "message": new_message.message,
            "message_type": new_message.message_type,
            "file_id": new_message.file_id,
            "file_name": new_message.file_name,
            "file_size": new_message.file_size,
            "mime_type": new_message.mime_type,
            "created_at": new_message.created_at
        }

    finally:

        # Always remove temporary file
        if temp_file_path and os.path.exists(temp_file_path):
            os.remove(temp_file_path)

# ============================================================
# GET MESSAGES
# ============================================================




# ============================================================
# WEBSOCKET CHAT
# ============================================================
@app.get(
    "/chats/{chat_id}/messages",
    response_model=list[MessageResponse]
)
def get_messages(
    chat_id: int = Path(..., ge=1),
    limit: int = Query(
    50,
    ge=1,
    le=100
),
offset: int = Query(
    0,
    ge=0
),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    # Check whether current user belongs to this chat

    membership = db.query(
        ChatMember
    ).filter(
        ChatMember.chat_id == chat_id,
        ChatMember.user_id == current_user.id
    ).first()


    if membership is None:

        raise HTTPException(
            status_code=403,
            detail="You are not a member of this chat"
        )


    # Get messages

    messages = db.query(
        Message
    ).options(
        joinedload(Message.sender)
    ).filter(
        Message.chat_id == chat_id
    ).order_by(
        Message.created_at.desc()
    ).offset(
        offset
    ).limit(
        limit
    ).all()

    # Create response

    return [
    {
        "id": message.id,
        "chat_id": message.chat_id,
        "sender_id": message.sender_id,
        "sender_username": message.sender.username,
        "message": message.message,
        "message_type": message.message_type,
        "file_id": message.file_id,
        "file_name": message.file_name,
        "file_size": message.file_size,
        "mime_type": message.mime_type,
        "created_at": message.created_at
    }
    for message in messages
]


@app.websocket(
    "/ws/chats/{chat_id}"
)
async def websocket_chat(
    websocket: WebSocket,
    chat_id: int,
    db: Session = Depends(get_db)
):

    if chat_id < 1:

        await websocket.close(
            code=1008
        )

        return


    token = websocket.query_params.get(
        "token"
    )


    if token is None:

        await websocket.close(
            code=1008
        )

        return


    try:

        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        if payload.get("type") != "access":

            await websocket.close(
                code=1008
            )

            return


        user_id = payload.get("sub")


        if user_id is None:

            await websocket.close(
                code=1008
            )

            return


        user_id = int(user_id)


    except (JWTError, ValueError):

        await websocket.close(
            code=1008
        )

        return


    current_user = db.query(
        User
    ).filter(
        User.id == user_id
    ).first()


    if current_user is None:

        await websocket.close(
            code=1008
        )

        return


    membership = db.query(
        ChatMember
    ).filter(
        ChatMember.chat_id == chat_id,
        ChatMember.user_id == user_id
    ).first()


    if membership is None:

        await websocket.close(
            code=1008
        )

        return


    await manager.connect(
        chat_id,
        websocket,
        current_user.id,
        current_user.username

    )

    await manager.send_status(
    chat_id,
    current_user.id,
    current_user.username,
    True,
    websocket
)


    try:

        while True:

            message_text = await websocket.receive_text()


            if not message_text.strip():

                continue


            new_message = Message(
    chat_id=chat_id,
    sender_id=current_user.id,
    message=message_text,
    message_type="text"
)


            try:

                db.add(new_message)

                db.commit()

                db.refresh(new_message)

            except Exception:

                db.rollback()

                logger.exception(
                    "Failed to save message in chat %s",
                    chat_id
                )

                continue


            message_data = {
    "id": new_message.id,
    "chat_id": new_message.chat_id,
    "sender_id": new_message.sender_id,
    "sender_username": current_user.username,
    "message": new_message.message,
    "message_type": new_message.message_type,
    "file_id": new_message.file_id,
    "file_name": new_message.file_name,
    "file_size": new_message.file_size,
    "mime_type": new_message.mime_type,
    "created_at": new_message.created_at.isoformat()
}


            await manager.broadcast(
                chat_id,
                message_data
            )


    except WebSocketDisconnect:
        manager.disconnect(
        chat_id,
        websocket
    )
        await manager.send_status(
        chat_id,
        current_user.id,
        current_user.username,
        False
    )


    except Exception:

        logger.exception(
            "WebSocket error in chat %s",
            chat_id
        )

        manager.disconnect(
            chat_id,
            websocket
        )


@app.get(
    "/users/search",
    response_model=list[UserSearchResponse]
)
def search_users(
    username: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    users = db.query(User).filter(
        User.username.ilike(f"{username}%"),
        User.id != current_user.id
    ).limit(20).all()

    return users

@app.put(
    "/messages/{message_id}",
    response_model=MessageResponse
)
async def edit_message(
    message_id: int,
    message_data: MessageUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    # Find the message

    message = db.query(
        Message
    ).filter(
        Message.id == message_id
    ).first()


    if message is None:

        raise HTTPException(
            status_code=404,
            detail="Message not found"
        )


    # Check message ownership

    if message.sender_id != current_user.id:

        raise HTTPException(
            status_code=403,
            detail="You can only edit your own messages"
        )


    # Update message

    message.message = message_data.message

    db.commit()

    db.refresh(message)

    # Broadcast edited message to both users
    updated_message_data = {
    "type": "message_edited",
    "id": message.id,
    "chat_id": message.chat_id,
    "sender_id": message.sender_id,
    "sender_username": current_user.username,
    "message": message.message,
    "message_type": message.message_type,
    "file_id": message.file_id,
    "file_name": message.file_name,
    "file_size": message.file_size,
    "mime_type": message.mime_type,
    "created_at": message.created_at.isoformat()
}
    await manager.broadcast(
    message.chat_id,
    updated_message_data
)


    return {
    "id": message.id,
    "chat_id": message.chat_id,
    "sender_id": message.sender_id,
    "sender_username": current_user.username,
    "message": message.message,
    "message_type": message.message_type,
    "file_id": message.file_id,
    "file_name": message.file_name,
    "file_size": message.file_size,
    "mime_type": message.mime_type,
    "created_at": message.created_at
}

@app.delete("/messages/{message_id}")
async def delete_message(
    message_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    # Find the message

    message = db.query(
        Message
    ).filter(
        Message.id == message_id
    ).first()

    if message is None:

        raise HTTPException(
            status_code=404,
            detail="Message not found"
        )

    # Check message ownership

    if message.sender_id != current_user.id:

        raise HTTPException(
            status_code=403,
            detail="You can only delete your own messages"
        )

    # Delete message

    db.delete(message)

    db.commit()

    # Broadcast deletion to both users
    deleted_message_data = {
    "type": "message_deleted",
    "id": message_id,
    "chat_id": message.chat_id
}
    await manager.broadcast(
    message.chat_id,
    deleted_message_data
)
    return {
        "detail": "Message deleted successfully"
    }

# =====================================================
# DELETE FILE MESSAGE FROM CHAT ONLY
# =====================================================

@app.delete("/messages/{message_id}/file")
async def delete_file_message(
    message_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    # Find the message
    message = db.query(Message).filter(
        Message.id == message_id
    ).first()

    if message is None:
        raise HTTPException(
            status_code=404,
            detail="Message not found"
        )

    # Check message ownership
    if message.sender_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You can only delete your own files"
        )

    # Check that this is a file message
    if not message.file_id:
        raise HTTPException(
            status_code=400,
            detail="This message does not contain a file"
        )

    chat_id = message.chat_id

    # Delete only the PostgreSQL message record
    db.delete(message)
    db.commit()

    # Notify both users
    await manager.broadcast(
        chat_id,
        {
            "type": "message_deleted",
            "id": message_id,
            "chat_id": chat_id
        }
    )

    return {
        "detail": "File removed from chat successfully"
    }

@app.post(
    "/refresh",
    response_model=TokenResponse
)
def refresh_token(
    token_data: RefreshTokenRequest,
    db: Session = Depends(get_db)
):

    try:

        payload = jwt.decode(
            token_data.refresh_token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        # Make sure this is a refresh token

        if payload.get("type") != "refresh":

            raise HTTPException(
                status_code=401,
                detail="Invalid refresh token"
            )

        user_id = payload.get("sub")

        if user_id is None:

            raise HTTPException(
                status_code=401,
                detail="Invalid refresh token"
            )

        user_id = int(user_id)

    except (JWTError, ValueError):

        raise HTTPException(
            status_code=401,
            detail="Invalid or expired refresh token"
        )


    # Find refresh token in database

    stored_token = db.query(
        RefreshToken
    ).filter(
        RefreshToken.token == token_data.refresh_token
    ).first()


    if stored_token is None:

        raise HTTPException(
            status_code=401,
            detail="Refresh token not found"
        )


    # Check whether token belongs to the same user

    if stored_token.user_id != user_id:

        raise HTTPException(
            status_code=401,
            detail="Invalid refresh token"
        )


    # Check whether token has already been revoked

    if stored_token.revoked:

        raise HTTPException(
            status_code=401,
            detail="Refresh token has been revoked"
        )


    # Find user

    user = db.query(
        User
    ).filter(
        User.id == user_id
    ).first()


    if user is None:

        raise HTTPException(
            status_code=401,
            detail="User no longer exists"
        )


    # Revoke old refresh token

    stored_token.revoked = True


    # Create new access token

    access_token = create_access_token(
        user.id
    )


    # Create new refresh token

    new_refresh_token = create_refresh_token(
        user.id,
        db
    )


    return {
        "access_token": access_token,
        "refresh_token": new_refresh_token,
        "token_type": "bearer"
    }

@app.post("/forgot-password")
@limiter.limit("3/minute")
def forgot_password(
    request: Request,
    reset_request: PasswordResetRequest,
    db: Session = Depends(get_db)
):

    user = db.query(
        User
    ).filter(
        User.email == reset_request.email
    ).first()

    if user is None:

        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    # Generate secure reset token

    reset_token = secrets.token_urlsafe(32)

    # Token expires in 30 minutes

    expires_at = datetime.now(
        timezone.utc
    ) + timedelta(
        minutes=30
    )

    # Store token

    reset_token_record = PasswordResetToken(
        user_id=user.id,
        token=reset_token,
        expires_at=expires_at,
        used=False
    )

    db.add(reset_token_record)

    db.commit()

    return {
        "message": "Password reset token created",
        "reset_token": reset_token
    }

@app.post("/reset-password")
@limiter.limit("3/minute")
def reset_password(
    request: Request,
    reset_request: PasswordResetConfirm,
    db: Session = Depends(get_db)
):

    # Find reset token

    reset_token = db.query(
        PasswordResetToken
    ).filter(
        PasswordResetToken.token == reset_request.reset_token
    ).first()


    if reset_token is None:

        raise HTTPException(
            status_code=400,
            detail="Invalid reset token"
        )


    # Check whether token was already used

    if reset_token.used:

        raise HTTPException(
            status_code=400,
            detail="Reset token has already been used"
        )


    # Check whether token has expired

    if reset_token.expires_at < datetime.utcnow():

        raise HTTPException(
            status_code=400,
            detail="Reset token has expired"
        )


    # Find user

    user = db.query(
        User
    ).filter(
        User.id == reset_token.user_id
    ).first()


    if user is None:

        raise HTTPException(
            status_code=404,
            detail="User not found"
        )


    # Hash the new password

    hashed_password = pwd_context.hash(
        reset_request.new_password
    )


    # Update password

    user.password_hash = hashed_password


    # Mark reset token as used

    reset_token.used = True


    db.commit()


    return {
        "message": "Password reset successfully"
    }

@app.get("/files/{file_id}")
async def get_file(
    file_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Find the message containing this file
    message = db.query(Message).filter(
        Message.file_id == file_id
    ).first()

    if message is None:
        raise HTTPException(
            status_code=404,
            detail="File not found"
        )

    # Verify that the user belongs to the chat
    membership = db.query(ChatMember).filter(
        ChatMember.chat_id == message.chat_id,
        ChatMember.user_id == current_user.id
    ).first()

    if membership is None:
        raise HTTPException(
            status_code=403,
            detail="You do not have access to this file"
        )

    try:
        file_data = download_file(file_id)
    except Exception:
        logger.exception("Failed to download file: %s", file_id)
        raise HTTPException(
            status_code=500,
            detail="Failed to download file"
        )

    return StreamingResponse(
        file_data,
        media_type=message.mime_type or "application/octet-stream",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{message.file_name}"'
            )
        }
    )
#change user name
@app.put("/users/me/username")
def change_username(
    data: UsernameUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    existing_user = db.query(User).filter(
        User.username == data.username,
        User.id != current_user.id
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Username already exists"
        )

    current_user.username = data.username

    db.commit()
    db.refresh(current_user)

    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email
    }
#DELETE USER


@app.delete("/users/me")
def delete_account(
    data: DeleteAccountRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Verify current password
    if not pwd_context.verify(data.password, current_user.password_hash):
        raise HTTPException(
            status_code=400,
            detail="Incorrect password"
        )

    user_id = current_user.id

    try:
        # Delete refresh tokens
        db.query(RefreshToken).filter(
            RefreshToken.user_id == user_id
        ).delete(synchronize_session=False)

        # Preserve messages but anonymize their sender
        db.query(Message).filter(
            Message.sender_id == user_id
        ).update(
            {Message.sender_id: None},
            synchronize_session=False
        )

        # Delete user account
        user_to_delete = db.query(User).filter(
            User.id == user_id
        ).first()

        db.delete(user_to_delete)

        # Save all changes
        db.commit()

    except Exception:
        db.rollback()
        logger.exception(
            "Failed to delete user account: %s",
            user_id
        )

        raise HTTPException(
            status_code=500,
            detail="Failed to delete account"
        )

    return {
        "message": "Account deleted successfully"
    }
