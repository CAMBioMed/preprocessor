from pathlib import Path

from preprocessor.gui.jobs.add_photo_job import AddPhotoJob


def test_should_populate_photo_metadata_when_photo_model_is_appended(tmp_path: Path) -> None:
    """Should populate photo metadata when a photo model is appended."""
    repo_root = Path(__file__).resolve().parent.parent.parent
    photos_dir = (repo_root / "tests" / "preprocessor" / "photos").resolve()
    img1 = (photos_dir / "IMG_1054.JPG").resolve()
    assert img1.exists(), f"Example image not found: {img1}"

    # Create a temporary project file path under the repo root to ensure relative/absolute handling.
    project_file = tmp_path / "proj.pbproj"
    project_file.parent.mkdir(parents=True, exist_ok=True)

    # Use the shared AddPhotoJob implementation
    job = AddPhotoJob(img1)
    job.process()
    photo = job.result

    # The photo metadata should have been populated from EXIF
    assert photo is not None
    assert photo.metadata["camera"] == "Canon Canon PowerShot G9"
    assert photo.metadata["date"] == "2016-05-29T16:45:03"
    assert photo.width > 0
    assert photo.height > 0
    # No GPS in these example images.
    assert "latitude" not in photo.metadata
    assert "longitude" not in photo.metadata
