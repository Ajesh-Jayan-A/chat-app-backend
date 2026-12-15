from fastapi.testclient import TestClient

from app.main import app
from app.drive import delete_file
from io import BytesIO

client = TestClient(app)

def test_register():

    response = client.post(
        "/register",
        json={
            "username": "pytest_user",
            "email": "pytest@example.com",
            "password": "TestPassword123"
        }
    )

    assert response.status_code == 200


def test_login():

    register_response = client.post(
        "/register",
        json={
            "username": "pytest_login_user",
            "email": "pytest_login@example.com",
            "password": "TestPassword123"
        }
    )

    assert register_response.status_code == 200

    login_response = client.post(
        "/login",
        data={
            "username": "pytest_login_user",
            "password": "TestPassword123"
        }
    )

    assert login_response.status_code == 200

    data = login_response.json()

    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"


def test_login_wrong_password():

    register_response = client.post(
        "/register",
        json={
            "username": "pytest_wrong_password",
            "email": "wrong_password@example.com",
            "password": "CorrectPassword123"
        }
    )

    assert register_response.status_code == 200

    login_response = client.post(
        "/login",
        data={
            "username": "pytest_wrong_password",
            "password": "WrongPassword123"
        }
    )

    assert login_response.status_code == 401


def test_access_token():

    register_response = client.post(
        "/register",
        json={
            "username": "pytest_token_user",
            "email": "token@example.com",
            "password": "TestPassword123"
        }
    )

    assert register_response.status_code == 200

    login_response = client.post(
        "/login",
        data={
            "username": "pytest_token_user",
            "password": "TestPassword123"
        }
    )

    assert login_response.status_code == 200

    access_token = login_response.json()["access_token"]

    response = client.get(
        "/me",
        headers={
            "Authorization": f"Bearer {access_token}"
        }
    )

    assert response.status_code == 200


def test_me_without_token():

    response = client.get(
        "/me"
    )

    assert response.status_code == 401

def test_send_message():

    # Register first user
    register_response = client.post(
        "/register",
        json={
            "username": "pytest_sender",
            "email": "sender@example.com",
            "password": "TestPassword123"
        }
    )

    assert register_response.status_code == 200

    sender_id = register_response.json()["id"]

    # Login first user
    login_response = client.post(
        "/login",
        data={
            "username": "pytest_sender",
            "password": "TestPassword123"
        }
    )

    assert login_response.status_code == 200

    access_token = login_response.json()["access_token"]

    # Register second user
    register_other = client.post(
        "/register",
        json={
            "username": "pytest_receiver",
            "email": "receiver@example.com",
            "password": "TestPassword123"
        }
    )

    assert register_other.status_code == 200

    receiver_id = register_other.json()["id"]

    assert sender_id != receiver_id

    # Create chat
    chat_response = client.post(
        "/chats",
        json={
            "user_id": receiver_id
        },
        headers={
            "Authorization": f"Bearer {access_token}"
        }
    )

    assert chat_response.status_code == 200

    chat_id = chat_response.json()["id"]

    # Send message
    message_response = client.post(
    f"/chats/{chat_id}/messages",
    data={
        "message": "Hello from pytest"
    },
    headers={
        "Authorization": f"Bearer {access_token}"
    }
)
    assert message_response.status_code == 200

    data = message_response.json()

    assert data["message"] == "Hello from pytest"
    assert data["message_type"] == "text"
    assert data["file_id"] is None
    assert data["file_name"] is None
    assert data["file_size"] is None
    assert data["mime_type"] is None

def test_get_messages():

    # Register first user
    register_response = client.post(
        "/register",
        json={
            "username": "pytest_get_sender",
            "email": "get_sender@example.com",
            "password": "TestPassword123"
        }
    )

    assert register_response.status_code == 200

    login_response = client.post(
        "/login",
        data={
            "username": "pytest_get_sender",
            "password": "TestPassword123"
        }
    )

    assert login_response.status_code == 200

    access_token = login_response.json()["access_token"]

    # Register second user
    register_other = client.post(
        "/register",
        json={
            "username": "pytest_get_receiver",
            "email": "get_receiver@example.com",
            "password": "TestPassword123"
        }
    )

    assert register_other.status_code == 200

    receiver_id = register_other.json()["id"]

    # Create chat
    chat_response = client.post(
        "/chats",
        json={
            "user_id": receiver_id
        },
        headers={
            "Authorization": f"Bearer {access_token}"
        }
    )

    assert chat_response.status_code == 200

    chat_id = chat_response.json()["id"]

    # Send a message
    send_response = client.post(
    f"/chats/{chat_id}/messages",
    data={
        "message": "Testing message retrieval"
    },
    headers={
        "Authorization": f"Bearer {access_token}"
    }
)

    assert send_response.status_code == 200

    # Get messages
    response = client.get(
        f"/chats/{chat_id}/messages",
        headers={
            "Authorization": f"Bearer {access_token}"
        }
    )

    assert response.status_code == 200

    messages = response.json()

    assert len(messages) == 1

    assert messages[0]["message"] == "Testing message retrieval"
    assert messages[0]["message_type"] == "text"
    assert messages[0]["file_id"] is None
    assert messages[0]["file_name"] is None
    assert messages[0]["file_size"] is None
    assert messages[0]["mime_type"] is None

def test_send_file_message(client, monkeypatch):
    # Fake Google Drive upload
    def fake_upload_file(file_path, file_name, mime_type):
        return {
            "id": "fake-drive-file-123",
            "name": file_name,
            "size": "12",
            "mimeType": mime_type
        }

    monkeypatch.setattr("app.main.upload_file", fake_upload_file)

    # Register user
    register_response = client.post(
        "/register",
        json={
            "username": "fileuser",
            "email": "fileuser@example.com",
            "password": "password123"
        }
    )
    assert register_response.status_code == 200

    # Login
    login_response = client.post(
    "/login",
    data={
        "username": "fileuser",
        "password": "password123"
    }
)
    assert login_response.status_code == 200

    access_token = login_response.json()["access_token"]

    # Create another user
    client.post(
        "/register",
        json={
            "username": "fileuser2",
            "email": "fileuser2@example.com",
            "password": "password123"
        }
    )

    # Create chat
    chat_response = client.post(
        "/chats",
        json={"user_id": 2},
        headers={
            "Authorization": f"Bearer {access_token}"
        }
    )
    assert chat_response.status_code == 200

    chat_id = chat_response.json()["id"]

    # Upload file
    file_content = b"Hello test file"

    response = client.post(
        f"/chats/{chat_id}/messages",
        data={
            "message": "Here is a file"
        },
        files={
            "file": (
                "test.txt",
                file_content,
                "text/plain"
            )
        },
        headers={
            "Authorization": f"Bearer {access_token}"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "Here is a file"
    assert data["message_type"] == "file"
    assert data["file_id"] == "fake-drive-file-123"
    assert data["file_name"] == "test.txt"
    assert data["file_size"] == len(file_content)
    assert data["mime_type"] == "text/plain"

def test_download_file(client, monkeypatch):
    # Fake Google Drive download
    def fake_download_file(file_id):
        assert file_id == "fake-drive-file-123"
        return BytesIO(b"Hello test file")

    monkeypatch.setattr("app.main.download_file", fake_download_file)

    # Register first user
    register_response = client.post(
        "/register",
        json={
            "username": "download_user",
            "email": "download@example.com",
            "password": "password123"
        }
    )

    assert register_response.status_code == 200

    user_id = register_response.json()["id"]

    # Login
    login_response = client.post(
        "/login",
        data={
            "username": "download_user",
            "password": "password123"
        }
    )

    assert login_response.status_code == 200

    access_token = login_response.json()["access_token"]

    # Register second user
    register_other = client.post(
        "/register",
        json={
            "username": "download_receiver",
            "email": "download_receiver@example.com",
            "password": "password123"
        }
    )

    assert register_other.status_code == 200

    receiver_id = register_other.json()["id"]

    assert user_id != receiver_id

    # Create chat
    chat_response = client.post(
        "/chats",
        json={
            "user_id": receiver_id
        },
        headers={
            "Authorization": f"Bearer {access_token}"
        }
    )

    assert chat_response.status_code == 200

    chat_id = chat_response.json()["id"]

    # Upload fake file
    def fake_upload_file(file_path, file_name, mime_type):
        return {
            "id": "fake-drive-file-123",
            "name": file_name,
            "size": "15",
            "mimeType": mime_type
        }

    monkeypatch.setattr("app.main.upload_file", fake_upload_file)

    upload_response = client.post(
        f"/chats/{chat_id}/messages",
        data={
            "message": "Test download"
        },
        files={
            "file": (
                "test.txt",
                b"Hello test file",
                "text/plain"
            )
        },
        headers={
            "Authorization": f"Bearer {access_token}"
        }
    )

    assert upload_response.status_code == 200

    file_id = upload_response.json()["file_id"]

    assert file_id == "fake-drive-file-123"

    # Download file
    download_response = client.get(
        f"/files/{file_id}",
        headers={
            "Authorization": f"Bearer {access_token}"
        }
    )

    assert download_response.status_code == 200
    assert download_response.content == b"Hello test file"
    assert download_response.headers["content-type"].startswith("text/plain")
def test_download_file_without_token(client):
    response = client.get(
        "/files/fake-drive-file-123"
    )

    assert response.status_code == 401

def test_download_file_non_member(client, monkeypatch):
    # Fake Google Drive download
    def fake_download_file(file_id):
        return BytesIO(b"Secret file")

    monkeypatch.setattr("app.main.download_file", fake_download_file)

    # User 1
    register_response = client.post(
        "/register",
        json={
            "username": "file_owner",
            "email": "owner@example.com",
            "password": "password123"
        }
    )

    assert register_response.status_code == 200

    login_response = client.post(
        "/login",
        data={
            "username": "file_owner",
            "password": "password123"
        }
    )

    assert login_response.status_code == 200

    owner_token = login_response.json()["access_token"]

    # User 2
    register_response = client.post(
        "/register",
        json={
            "username": "file_other",
            "email": "other@example.com",
            "password": "password123"
        }
    )

    assert register_response.status_code == 200

    other_user_id = register_response.json()["id"]

    # Create chat owned by user 1
    chat_response = client.post(
        "/chats",
        json={
            "user_id": other_user_id
        },
        headers={
            "Authorization": f"Bearer {owner_token}"
        }
    )

    assert chat_response.status_code == 200

    # The second user is actually a member of this chat,
    # so we need a third user who is NOT a member.
    register_response = client.post(
        "/register",
        json={
            "username": "outside_user",
            "email": "outside@example.com",
            "password": "password123"
        }
    )

    assert register_response.status_code == 200

    # Create a fake file message using the owner
    chat_id = chat_response.json()["id"]

    def fake_upload_file(file_path, file_name, mime_type):
        return {
            "id": "private-file-123",
            "name": file_name,
            "size": "11",
            "mimeType": mime_type
        }

    monkeypatch.setattr("app.main.upload_file", fake_upload_file)

    upload_response = client.post(
        f"/chats/{chat_id}/messages",
        data={
            "message": "Private file"
        },
        files={
            "file": (
                "private.txt",
                b"Private file",
                "text/plain"
            )
        },
        headers={
            "Authorization": f"Bearer {owner_token}"
        }
    )

    assert upload_response.status_code == 200

    # Login as outside user
    login_response = client.post(
        "/login",
        data={
            "username": "outside_user",
            "password": "password123"
        }
    )

    assert login_response.status_code == 200

    outside_token = login_response.json()["access_token"]

    # Attempt to download private file
    response = client.get(
        "/files/private-file-123",
        headers={
            "Authorization": f"Bearer {outside_token}"
        }
    )

    assert response.status_code == 403

def test_download_nonexistent_file(client):
    # Register user
    register_response = client.post(
        "/register",
        json={
            "username": "missing_file_user",
            "email": "missing@example.com",
            "password": "password123"
        }
    )

    assert register_response.status_code == 200

    login_response = client.post(
        "/login",
        data={
            "username": "missing_file_user",
            "password": "password123"
        }
    )

    assert login_response.status_code == 200

    access_token = login_response.json()["access_token"]

    response = client.get(
        "/files/nonexistent-file-id",
        headers={
            "Authorization": f"Bearer {access_token}"
        }
    )

    assert response.status_code == 404

def test_delete_file(monkeypatch):
    deleted_file_ids = []

    class FakeFiles:
        def delete(self, fileId):
            deleted_file_ids.append(fileId)

            class FakeRequest:
                def execute(self):
                    return None

            return FakeRequest()

    class FakeDriveService:
        def files(self):
            return FakeFiles()

    monkeypatch.setattr(
        "app.drive.get_drive_service",
        lambda: FakeDriveService()
    )

    result = delete_file("fake-drive-file-123")

    assert result is True
    assert deleted_file_ids == ["fake-drive-file-123"]

def test_cleanup_expired_files(client, monkeypatch):
    from datetime import datetime, timedelta

    from app.cleanup import cleanup_expired_files
    from app.models import Message
    from tests.conftest import TestingSessionLocal

    monkeypatch.setattr(
    "app.cleanup.SessionLocal",
    TestingSessionLocal
)
    deleted_files = []

    def fake_delete_file(file_id):
        deleted_files.append(file_id)

    monkeypatch.setattr(
        "app.cleanup.delete_file",
        fake_delete_file
    )

    # Register first user
    register_response = client.post(
        "/register",
        json={
            "username": "cleanup_user",
            "email": "cleanup@example.com",
            "password": "password123"
        }
    )

    assert register_response.status_code == 200

    user_id = register_response.json()["id"]

    # Login
    login_response = client.post(
        "/login",
        data={
            "username": "cleanup_user",
            "password": "password123"
        }
    )

    assert login_response.status_code == 200

    access_token = login_response.json()["access_token"]

    # Register second user
    register_other = client.post(
        "/register",
        json={
            "username": "cleanup_receiver",
            "email": "cleanup_receiver@example.com",
            "password": "password123"
        }
    )

    assert register_other.status_code == 200

    receiver_id = register_other.json()["id"]

    # Create chat
    chat_response = client.post(
        "/chats",
        json={
            "user_id": receiver_id
        },
        headers={
            "Authorization": f"Bearer {access_token}"
        }
    )

    assert chat_response.status_code == 200

    chat_id = chat_response.json()["id"]

    # Create an expired file message directly in the database
    db = TestingSessionLocal()

    old_message = Message(
        chat_id=chat_id,
        sender_id=user_id,
        message="Old file",
        message_type="file",
        file_id="expired-file-123",
        file_name="old.txt",
        file_size=100,
        mime_type="text/plain",
        created_at=datetime.utcnow() - timedelta(days=15)
    )

    db.add(old_message)
    db.commit()
    db.refresh(old_message)

    message_id = old_message.id

    db.close()

    # Run cleanup
    deleted_count = cleanup_expired_files()

    assert deleted_count == 1
    assert deleted_files == ["expired-file-123"]

    # Verify database
    db = TestingSessionLocal()

    try:
        message = db.query(Message).filter(
            Message.id == message_id
        ).first()

        assert message is not None

        # Message itself should remain
        assert message.message == "Old file"

        # File metadata should be removed
        assert message.file_id is None
        assert message.file_name is None
        assert message.file_size is None
        assert message.mime_type is None
        assert message.message_type == "text"

    finally:
        db.close()

def test_cleanup_keeps_recent_files(client, monkeypatch):
    from datetime import datetime, timedelta

    from app.cleanup import cleanup_expired_files
    from app.database import SessionLocal
    from app.models import Message

    deleted_files = []

    def fake_delete_file(file_id):
        deleted_files.append(file_id)

    monkeypatch.setattr(
        "app.cleanup.delete_file",
        fake_delete_file
    )

    # Register first user
    register_response = client.post(
        "/register",
        json={
            "username": "recent_file_user",
            "email": "recent@example.com",
            "password": "password123"
        }
    )

    assert register_response.status_code == 200

    user_id = register_response.json()["id"]

    # Login
    login_response = client.post(
        "/login",
        data={
            "username": "recent_file_user",
            "password": "password123"
        }
    )

    assert login_response.status_code == 200

    access_token = login_response.json()["access_token"]

    # Register second user
    register_other = client.post(
        "/register",
        json={
            "username": "recent_receiver",
            "email": "recent_receiver@example.com",
            "password": "password123"
        }
    )

    assert register_other.status_code == 200

    receiver_id = register_other.json()["id"]

    # Create chat
    chat_response = client.post(
        "/chats",
        json={
            "user_id": receiver_id
        },
        headers={
            "Authorization": f"Bearer {access_token}"
        }
    )

    assert chat_response.status_code == 200

    chat_id = chat_response.json()["id"]

    # Create a recent file message
    db = SessionLocal()

    recent_message = Message(
        chat_id=chat_id,
        sender_id=user_id,
        message="Recent file",
        message_type="file",
        file_id="recent-file-123",
        file_name="recent.txt",
        file_size=100,
        mime_type="text/plain",
        created_at=datetime.utcnow() - timedelta(days=5)
    )

    db.add(recent_message)
    db.commit()
    db.refresh(recent_message)

    message_id = recent_message.id

    db.close()

    # Run cleanup
    deleted_count = cleanup_expired_files()

    # Nothing should be deleted
    assert deleted_count == 0
    assert deleted_files == []

    # Verify file metadata is still present
    db = SessionLocal()

    try:
        message = db.query(Message).filter(
            Message.id == message_id
        ).first()

        assert message is not None
        assert message.message == "Recent file"
        assert message.message_type == "file"
        assert message.file_id == "recent-file-123"
        assert message.file_name == "recent.txt"
        assert message.file_size == 100
        assert message.mime_type == "text/plain"

    finally:
        db.close()

def test_scheduler_start_stop(monkeypatch):
    from app.scheduler import scheduler, start_scheduler, stop_scheduler

    # Make sure it starts clean
    if scheduler.running:
        stop_scheduler()

    start_scheduler()

    assert scheduler.running is True

    jobs = scheduler.get_jobs()

    assert len(jobs) == 1
    assert jobs[0].id == "cleanup_expired_files"

    # Calling start again should not create a duplicate job
    start_scheduler()

    jobs = scheduler.get_jobs()

    assert len(jobs) == 1
    assert jobs[0].id == "cleanup_expired_files"

    stop_scheduler()

    assert scheduler.running is False

def test_change_username(client):
    # Register user
    response = client.post(
        "/register",
        json={
            "username": "oldname",
            "email": "oldname@example.com",
            "password": "password123"
        }
    )

    assert response.status_code == 200

    # Login
    response = client.post(
        "/login",
        data={
            "username": "oldname",
            "password": "password123"
        }
    )

    assert response.status_code == 200

    token = response.json()["access_token"]

    # Change username
    response = client.put(
        "/users/me/username",
        headers={
            "Authorization": f"Bearer {token}"
        },
        json={
            "username": "newname"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == 1
    assert data["username"] == "newname"
    assert data["email"] == "oldname@example.com"

def test_change_username_already_exists(client):
    # Register first user
    response = client.post(
        "/register",
        json={
            "username": "userone",
            "email": "userone@example.com",
            "password": "password123"
        }
    )

    assert response.status_code == 200

    # Register second user
    response = client.post(
        "/register",
        json={
            "username": "usertwo",
            "email": "usertwo@example.com",
            "password": "password123"
        }
    )

    assert response.status_code == 200

    # Login as first user
    response = client.post(
        "/login",
        data={
            "username": "userone",
            "password": "password123"
        }
    )

    assert response.status_code == 200

    token = response.json()["access_token"]

    # Try to change to second user's username
    response = client.put(
        "/users/me/username",
        headers={
            "Authorization": f"Bearer {token}"
        },
        json={
            "username": "usertwo"
        }
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Username already exists"
