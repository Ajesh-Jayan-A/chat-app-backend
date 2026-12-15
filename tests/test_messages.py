def test_file_upload_broadcast(client, monkeypatch):
    # Mock Google Drive upload
    def mock_upload_file(file_path, file_name, mime_type):
        return {
            "id": "test-drive-file-id",
            "name": file_name,
            "size": 1234,
            "mimeType": mime_type
        }

    monkeypatch.setattr(
        "app.main.upload_file",
        mock_upload_file
    )

    # Mock WebSocket broadcast
    broadcast_data = {}

    async def mock_broadcast(chat_id, message, sender_websocket=None):
        broadcast_data["chat_id"] = chat_id
        broadcast_data["message"] = message
        broadcast_data["sender_websocket"] = sender_websocket

    monkeypatch.setattr(
        "app.main.manager.broadcast",
        mock_broadcast
    )

    # Register users
    client.post(
        "/register",
        json={
            "username": "user1",
            "email": "user1@example.com",
            "password": "password123"
        }
    )

    client.post(
        "/register",
        json={
            "username": "user2",
            "email": "user2@example.com",
            "password": "password123"
        }
    )

    # Login user1
    response = client.post(
        "/login",
        data={
            "username": "user1",
            "password": "password123"
        }
    )

    token = response.json()["access_token"]

    # Create chat with user2
    response = client.post(
        "/chats",
        json={"user_id": 2},
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200

    chat_id = response.json()["id"]

    # Upload file
    response = client.post(
        f"/chats/{chat_id}/messages",
        headers={"Authorization": f"Bearer {token}"},
        files={
            "file": (
                "test.txt",
                b"Hello test file",
                "text/plain"
            )
        }
    )

    assert response.status_code == 200

    data = response.json()

    # Verify HTTP response
    assert data["message_type"] == "file"
    assert data["file_id"] == "test-drive-file-id"
    assert data["file_name"] == "test.txt"
    assert data["file_size"] == len(b"Hello test file")
    assert data["mime_type"] == "text/plain"

    # Verify WebSocket broadcast
    assert broadcast_data["chat_id"] == chat_id

    broadcast_message = broadcast_data["message"]

    assert broadcast_message["id"] == data["id"]
    assert broadcast_message["chat_id"] == chat_id
    assert broadcast_message["sender_id"] == 1
    assert broadcast_message["sender_username"] == "user1"
    assert broadcast_message["message_type"] == "file"
    assert broadcast_message["file_id"] == "test-drive-file-id"
    assert broadcast_message["file_name"] == "test.txt"
    assert broadcast_message["file_size"] == len(b"Hello test file")
    assert broadcast_message["mime_type"] == "text/plain"

def test_edit_message_returns_media_fields(client):
    # Register user
    response = client.post(
        "/register",
        json={
            "username": "edituser",
            "email": "edituser@example.com",
            "password": "password123"
        }
    )
    assert response.status_code == 200

    # Login
    response = client.post(
        "/login",
        data={
            "username": "edituser",
            "password": "password123"
        }
    )
    assert response.status_code == 200

    token = response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Create another user
    response = client.post(
        "/register",
        json={
            "username": "otheruser",
            "email": "otheruser@example.com",
            "password": "password123"
        }
    )
    assert response.status_code == 200

    # Create chat
    response = client.post(
        "/chats",
        json={"user_id": 2},
        headers=headers
    )
    assert response.status_code == 200

    chat_id = response.json()["id"]

    # Send message
    response = client.post(
        f"/chats/{chat_id}/messages",
        data={"message": "Original message"},
        headers=headers
    )
    assert response.status_code == 200

    message_id = response.json()["id"]

    # Edit message
    response = client.put(
        f"/messages/{message_id}",
        json={"message": "Edited message"},
        headers=headers
    )

    assert response.status_code == 200

    data = response.json()

    # Basic fields
    assert data["id"] == message_id
    assert data["chat_id"] == chat_id
    assert data["message"] == "Edited message"

    # Complete MessageResponse fields
    assert "message_type" in data
    assert "file_id" in data
    assert "file_name" in data
    assert "file_size" in data
    assert "mime_type" in data
    assert "created_at" in data

    # Text message should not have file metadata
    assert data["message_type"] == "text"
    assert data["file_id"] is None
    assert data["file_name"] is None
    assert data["file_size"] is None
    assert data["mime_type"] is None

def test_file_upload_db_failure_deletes_drive_file(client, monkeypatch):
    # Mock Google Drive upload
    def mock_upload_file(file_path, file_name, mime_type):
        return {
            "id": "orphan-drive-file-id",
            "name": file_name,
            "size": 1234,
            "mimeType": mime_type
        }

    monkeypatch.setattr(
        "app.main.upload_file",
        mock_upload_file
    )

    # Track Drive deletion
    deleted_files = []

    def mock_delete_file(file_id):
        deleted_files.append(file_id)
        return True

    monkeypatch.setattr(
        "app.main.delete_file",
        mock_delete_file
    )

    # Register users
    response = client.post(
        "/register",
        json={
            "username": "failureuser",
            "email": "failureuser@example.com",
            "password": "password123"
        }
    )
    assert response.status_code == 200

    response = client.post(
        "/register",
        json={
            "username": "failureother",
            "email": "failureother@example.com",
            "password": "password123"
        }
    )
    assert response.status_code == 200

    # Login
    response = client.post(
        "/login",
        data={
            "username": "failureuser",
            "password": "password123"
        }
    )
    assert response.status_code == 200

    token = response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Create chat
    response = client.post(
        "/chats",
        json={"user_id": 2},
        headers=headers
    )
    assert response.status_code == 200

    chat_id = response.json()["id"]

    # Replace the database dependency
    from app.database import get_db
    from app.main import app

    original_override = app.dependency_overrides[get_db]

    def failing_override():
        db = next(original_override())

        def failing_commit():
            raise Exception("Simulated database failure")

        db.commit = failing_commit

        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = failing_override

    try:
        response = client.post(
            f"/chats/{chat_id}/messages",
            headers=headers,
            files={
                "file": (
                    "failure.txt",
                    b"This upload should fail",
                    "text/plain"
                )
            }
        )
    finally:
        app.dependency_overrides[get_db] = original_override

    assert response.status_code == 500

    # Drive file must have been deleted
    assert deleted_files == ["orphan-drive-file-id"]
