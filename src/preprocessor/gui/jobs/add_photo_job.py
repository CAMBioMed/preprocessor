from datetime import date, datetime
from pathlib import Path

from pydantic import JsonValue

from preprocessor.core.serialization import Photo
from preprocessor.gui.jobs.qjobs import QJob


class AddPhotoJob(QJob):
    """
    Background job that creates a QPhotoModel from a file and extracts EXIF metadata.

    This core logic is shared by the GUI and tests to avoid duplication.
    """

    result: Photo | None = None
    """The result of this job."""

    def __init__(self, filepath: Path | str, name: str | None = None) -> None:
        self._filepath = Path(filepath)
        if not self._filepath.is_absolute():
            msg = f"Filepath must be absolute: {filepath}"
            raise ValueError(msg)
        name = name or self._filepath.name
        super().__init__(name=name)
        self.result = None

    def process(self) -> None:  # type: ignore[override]
        """Create a photo with imported dimensions and JSON-compatible EXIF metadata."""
        self.assert_not_cancelled()

        # Import here to avoid circular imports at module import time
        # Work with pydantic data objects in the worker thread (they are not QObjects)
        # Compute relative path and image dimensions without creating any QObject
        from PIL import Image

        from preprocessor.processing.exif import extract_exif_metadata

        with Image.open(self._filepath) as img:
            width, height = img.size

        self.assert_not_cancelled()

        exif_data = extract_exif_metadata(self._filepath)

        metadata: dict[str, JsonValue] = {}
        for key, exif_key in (
            ("date", "DateTime"),
            ("photographer", "Photographer"),
            ("camera", "Camera"),
            ("comments", "Comments"),
            ("latitude", "Latitude"),
            ("longitude", "Longitude"),
        ):
            value = exif_data.get(exif_key)
            if value is not None:
                metadata[key] = value.isoformat() if isinstance(value, (date, datetime)) else value

        # The main thread creates the QPhotoModel QObject from validated data.
        self.result = Photo(
            id=self._filepath.stem,
            image_path=self._filepath,
            width=width,
            height=height,
            metadata=metadata,
        )
        # Report trivial progress/status
        self.update_progress(1, 1)
        self.update_status("Added")
