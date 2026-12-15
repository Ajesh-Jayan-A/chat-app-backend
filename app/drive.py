from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload
from google.oauth2.credentials import Credentials
import io

SCOPES = ["https://www.googleapis.com/auth/drive"]


def get_drive_service():
    credentials = Credentials.from_authorized_user_file(
        "token.json",
        SCOPES
    )

    return build(
        "drive",
        "v3",
        credentials=credentials
    )


def upload_file(file_path: str, file_name: str, mime_type: str):
    drive_service = get_drive_service()

    file_metadata = {
        "name": file_name
    }

    media = MediaFileUpload(
        file_path,
        mimetype=mime_type
    )

    uploaded_file = drive_service.files().create(
        body=file_metadata,
        media_body=media,
        fields="id, name, size, mimeType"
    ).execute()

    return uploaded_file

def download_file(file_id: str):
    drive_service = get_drive_service()

    request = drive_service.files().get_media(
        fileId=file_id
    )

    file_data = io.BytesIO()

    downloader = MediaIoBaseDownload(
        file_data,
        request
    )

    done = False

    while not done:
        _, done = downloader.next_chunk()

    file_data.seek(0)

    return file_data

def delete_file(file_id: str):
    drive_service = get_drive_service()

    drive_service.files().delete(
        fileId=file_id
    ).execute()

    return True
