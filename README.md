# Real-Time Chat Application – Backend

## 1. Project Overview

This project is the backend of a real-time one-to-one chat application developed using **Python and FastAPI**.

It provides REST APIs and WebSocket communication to support user authentication, private conversations, real-time messaging, file sharing and account management.

The backend uses PostgreSQL for persistent data storage and Google Drive for file storage.

## 2. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend programming language |
| FastAPI | REST API development |
| PostgreSQL | Relational database |
| SQLAlchemy | ORM and database operations |
| Alembic | Database migrations |
| JWT | Authentication |
| Passlib / Bcrypt | Password hashing |
| WebSockets | Real-time communication |
| Google Drive API | File storage |
| Uvicorn | ASGI server |

## 3. Implemented Features

### User Authentication and Authorization
- User registration.
- User login.
- Password hashing.
- JWT-based authentication.
- Access token generation and validation.
- Refresh token implementation.
- Current user authentication endpoint.
- Protected API endpoints.

### Chat Management
- Creation of one-to-one conversations.
- Prevention of conversations with oneself.
- Existing conversation detection.
- Chat membership management.
- User search functionality.

### Real-Time Messaging
- WebSocket-based communication.
- Real-time message delivery.
- Message history retrieval.
- Online/offline status updates.
- Message editing.
- Message deletion.
- Real-time synchronization of message changes.

### File Sharing
- File uploads using Google Drive API.
- File downloads from Google Drive.
- File metadata storage in PostgreSQL.
- File type validation.
- Maximum upload size of 50 MB.
- Support for images, videos, audio and documents.
- Removal of attachment records from chats without deleting the original Google Drive file.

### Password Management
- Forgot password functionality.
- Password reset token generation.
- Password reset token expiration.
- Password reset validation.
- Password hashing after password changes.

### Account Management
- Username modification.
- Username uniqueness validation.
- Account deletion with current-password verification.
- Refresh token deletion during account removal.
- Anonymization of previously sent messages when an account is deleted.

### API and Application Handling
- Request validation using Pydantic schemas.
- Database transaction handling.
- Exception handling.
- API rate limiting.
- CORS configuration.
- Protected endpoints using authentication dependencies.

## 4. Project Structure

```text
chat_app/
│
├── app/
│   ├── main.py
│   ├── models.py
│   ├── schemas.py
│   └── database.py
│
├── alembic/
│
├── tests/
│
├── .env
├── .env.example
├── .gitignore
├── alembic.ini
├── requirements.txt
└── README.md
```

**Note:** The `.env`, `credentials.json` and `token.json` files are private configuration files and must not be committed to GitHub.

## 5. Database Design

The application uses PostgreSQL.

Main database tables include:

- `users` – Stores user information and password hashes.
- `chats` – Stores conversation information.
- `chat_members` – Manages users belonging to conversations.
- `messages` – Stores text messages and file metadata.
- `refresh_tokens` – Stores refresh token records.
- `password_reset_tokens` – Stores password reset token records.

SQLAlchemy is used for database operations and Alembic is used for database schema migrations.

## 6. API Documentation

FastAPI provides interactive API documentation.

After starting the backend locally, access:

**Swagger UI:**
http://127.0.0.1:8000/docs

**ReDoc:**
http://127.0.0.1:8000/redoc

## 7. Installation and Setup

### Prerequisites

- Python 3.10 or later
- PostgreSQL
- Git
- Google Cloud project with Google Drive API enabled

### Step 1: Clone the repository

```bash
git clone YOUR_BACKEND_REPOSITORY_URL
cd chat_app
```

### Step 2: Create a virtual environment

```bash
python -m venv venv
```

Activate it on Linux or Ubuntu:

```bash
source venv/bin/activate
```

### Step 3: Install dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure environment variables

Create a `.env` file in the backend root directory.

Configure the required variables:

```env
DATABASE_URL=your_postgresql_connection_url
SECRET_KEY=your_secure_jwt_secret
```

Google Drive OAuth credentials must also be configured securely.

Never commit actual credentials or secrets to the repository.

### Step 5: Configure the database

Create the PostgreSQL database and configure the connection.

Apply database migrations if your migration environment is configured:

```bash
alembic upgrade head
```

### Step 6: Start the backend server

```bash
uvicorn app.main:app --reload
```

The backend will be available at:

http://127.0.0.1:8000

## 8. WebSocket Communication

The application uses WebSockets for real-time messaging.

Local WebSocket endpoint:

```text
ws://127.0.0.1:8000/ws/chats/{chat_id}?token={JWT}
```

The connection uses JWT authentication to identify the user and communicate through the selected conversation.

## 9. Security

Security measures implemented include:

- Password hashing.
- JWT authentication.
- Protected API endpoints.
- Refresh token management.
- Password reset token expiration.
- File upload validation.
- Request validation.
- Rate limiting.
- CORS configuration.
- Current-password verification for account deletion.

Production deployment should use HTTPS and secure WebSocket connections (WSS), along with properly protected environment variables.

## 10. Future Deployment

The backend is intended to be deployed separately from the Next.js frontend.

Planned deployment architecture:

- Backend: Render
- Frontend: Vercel
- Database: Managed PostgreSQL
- File storage: Google Drive

## 11. Project Status

The backend development phase includes authentication, database integration, chat management, real-time messaging, file sharing and account management.

Production deployment and final testing across multiple devices are the next stages.
