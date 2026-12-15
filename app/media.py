# Maximum file size: 50 MB
MAX_FILE_SIZE = 50 * 1024 * 1024


# Allowed file extensions
ALLOWED_EXTENSIONS = {
    # Images
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".webp",

    # Videos
    ".mp4",
    ".webm",
    ".mov",

    # Documents
    ".pdf",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".ppt",
    ".pptx",
    ".txt",

    # Archives
    ".zip",
}


def validate_file_size(file_size: int):
    if file_size <= 0:
        raise ValueError("File cannot be empty")

    if file_size > MAX_FILE_SIZE:
        raise ValueError("File size cannot exceed 50 MB")


def validate_file(file_name: str, file_size: int):

    if not file_name or not file_name.strip():
        raise ValueError("File name cannot be empty")

    validate_file_size(file_size)

    # Get file extension
    file_name_lower = file_name.lower()

    if "." not in file_name_lower:
        raise ValueError("File must have an extension")

    extension = "." + file_name_lower.rsplit(".", 1)[1]

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError(
            f"File type '{extension}' is not allowed"
        )
