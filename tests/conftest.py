import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app

from fastapi.testclient import TestClient
import pytest

from app.main import app, limiter


load_dotenv()


TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL"
)


engine = create_engine(
    TEST_DATABASE_URL
)


TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)
Base.metadata.create_all(
    bind=engine
)
def override_get_db():

    db = TestingSessionLocal()

    try:
        yield db

    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db

@pytest.fixture(autouse=True)
def clean_database():

    db = TestingSessionLocal()

    try:
        db.execute(text("TRUNCATE TABLE messages, chat_members, chats, refresh_tokens, password_reset_tokens, users RESTART IDENTITY CASCADE"))
        db.commit()

        yield

    finally:
        db.close()
@pytest.fixture(autouse=True)
def disable_rate_limit():

    limiter.enabled = False

    yield

    limiter.enabled = True

@pytest.fixture
def client():
    return TestClient(app)
