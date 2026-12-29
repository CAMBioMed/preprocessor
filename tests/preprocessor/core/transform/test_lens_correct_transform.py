from pathlib import Path

import numpy as np
from _pytest.monkeypatch import MonkeyPatch

from preprocessor.core.message_reporter import CollectingMessageReporter
from preprocessor.core.serialization import LensCorrectionParams, Photo
from preprocessor.core.transform.image_transform import ImageTransformWorkItem
from preprocessor.core.transform.lens_correct_transform import LensCorrectTransform
from preprocessor.core.types import ImageRGB


def test_should_skip_lens_correction_when_no_lens_correction_requested() -> None:
    """Should skip lens correction when no lens correction requested."""
    # Arrange
    h, w = 32, 48
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    image = ImageRGB.from_rgb_array(arr)
    image_path = Path("/tmp/img1.jpg")  # noqa: S108
    image_id = "img1"
    params = Photo(
        id=image_id, image_path=image_path, width=w, height=h, metadata={}, params=[LensCorrectionParams(enabled=False)]
    )
    item = ImageTransformWorkItem(
        id=image_id,
        image_path=image_path,
        image=image,
        params=params,
    )
    transform = LensCorrectTransform()
    messages = CollectingMessageReporter()

    # Act
    out = transform(item, messages=messages)

    # Assert
    # Should return the same work item and add an info message indicating skip
    assert out is item
    assert any(m.code == "no_lens_correction_requested" for m in messages.messages)


def test_should_skip_when_lens_parameter_is_missing() -> None:
    """Should skip lens correction when lens parameters are absent."""
    # Arrange
    image_path = Path("/tmp/img-missing.jpg")  # noqa: S108
    params = Photo(id="missing", image_path=image_path, width=10, height=10, metadata={})
    image = ImageRGB.from_rgb_array(np.zeros((10, 10, 3), dtype=np.uint8))
    item = ImageTransformWorkItem(id=params.id, image_path=params.image_path, image=image, params=params)
    messages = CollectingMessageReporter()

    # Act
    result = LensCorrectTransform()(item, messages=messages)

    # Assert
    assert result is item
    assert any(message.code == "no_lens_correction_requested" for message in messages.messages)


def test_should_return_transformed_image_when_lens_correction_requested() -> None:
    """Should return transformed image when lens correction requested."""
    # Arrange
    h, w = 64, 64
    # simple test image: horizontal gradient
    arr = np.tile(np.arange(w, dtype=np.uint8), (h, 1))
    rgb = np.stack([arr, arr, arr], axis=2)
    image = ImageRGB.from_rgb_array(rgb)
    image_path = Path("/tmp/img2.jpg")  # noqa: S108
    image_id = "img2"
    lens_params = LensCorrectionParams(
        enabled=True,
        camera_matrix=None,
        coefficients=[0.0, 0.0, 0.0, 0.0],
    )
    params = Photo(id=image_id, image_path=image_path, width=w, height=h, metadata={}, params=[lens_params])
    item = ImageTransformWorkItem(
        id=image_id,
        image_path=image_path,
        image=image,
        params=params,
    )
    transform = LensCorrectTransform()
    messages = CollectingMessageReporter()

    # Act
    out = transform(item, messages=messages)

    # Assert
    # Should return a new work item with an ImageRGB of the same shape and no errors
    assert not messages.errors
    assert out is not item
    assert isinstance(out.image, ImageRGB)
    assert out.image.data.shape == image.data.shape


def test_should_return_original_and_error_when_cv2_raises(monkeypatch: MonkeyPatch) -> None:
    """Should return original work item and add an error when cv2 raises during transform."""
    # Arrange
    h, w = 32, 32
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    image = ImageRGB.from_rgb_array(arr)
    image_path = Path("/tmp/img3.jpg")  # noqa: S108
    image_id = "img3"
    lens_params = LensCorrectionParams(
        enabled=True,
        camera_matrix=None,
        coefficients=[0.0, 0.0, 0.0, 0.0],
    )
    params = Photo(id=image_id, image_path=image_path, width=w, height=h, metadata={}, params=[lens_params])
    item = ImageTransformWorkItem(
        id=image_id,
        image_path=image_path,
        image=image,
        params=params,
    )
    transform = LensCorrectTransform()
    messages = CollectingMessageReporter()

    # Force cv2.getOptimalNewCameraMatrix to raise
    import preprocessor.core.transform.lens_correct_transform as lct_mod

    def _boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(lct_mod.cv2, "getOptimalNewCameraMatrix", _boom)

    # Act
    out = transform(item, messages=messages)

    # Assert
    # The transform should catch the exception, attach an error message and return the original item
    assert out is item
    assert any(m.code == "lens_correction_failed" for m in messages.messages)
