from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

from pydantic import JsonValue
from PySide6.QtCore import Signal

from preprocessor.core.serialization import (
    CropParams,
    LensCorrectionParams,
    Matrix3x3,
    Photo,
    PhotoParam,
    Point2D,
    RulerParams,
    get_crop_param,
    get_lens_correction_params,
    get_ruler_param,
    set_crop_param,
    set_lens_correction_params,
    set_ruler_param,
)
from preprocessor.gui.model._q_model import QModel


class QPhotoModel(QModel[Photo]):
    """The model for a single photo in the project, used for the GUI."""

    on_id_changed: Signal = Signal(str)
    on_image_path_changed: Signal = Signal(Path)
    on_width_changed: Signal = Signal(int)
    on_height_changed: Signal = Signal(int)
    on_quadrat_changed: Signal = Signal(object)
    on_params_changed: Signal = Signal(object)
    on_lens_correction_changed: Signal = Signal(object)
    on_crop_changed: Signal = Signal(object)
    on_ruler_changed: Signal = Signal(object)
    on_metadata_changed: Signal = Signal(object)

    def __init__(self, data: Photo | dict[str, Any] | None = None) -> None:
        super().__init__(model_cls=Photo, data=data)

    @property
    def id(self) -> str:
        """The unique identifier of the photo."""
        return self._data.id

    @id.setter
    def id(self, value: str) -> None:
        self._set_field("id", value)

    @property
    def image_path(self) -> Path:
        """The path to the photo file."""
        return self._data.image_path

    @image_path.setter
    def image_path(self, value: Path) -> None:
        self._set_field("image_path", value)

    @property
    def width(self) -> int:
        """The image width in pixels."""
        return self._data.width

    @width.setter
    def width(self, value: int) -> None:
        self._set_field("width", value)

    @property
    def height(self) -> int:
        """The image height in pixels."""
        return self._data.height

    @height.setter
    def height(self, value: int) -> None:
        self._set_field("height", value)

    @property
    def quadrat(self) -> tuple[Point2D, Point2D, Point2D, Point2D] | None:
        """The strict serialized quadrat annotation, if present."""
        return self._data.quadrat

    @quadrat.setter
    def quadrat(self, value: tuple[Point2D, Point2D, Point2D, Point2D] | None) -> None:
        self._set_field("quadrat", value)

    @property
    def params(self) -> list[PhotoParam]:
        """The ordered photo processing parameters."""
        return self._data.params

    @params.setter
    def params(self, value: list[PhotoParam]) -> None:
        self._set_field("params", value)

    @property
    def lens_correction(self) -> LensCorrectionParams:
        """The last lens-correction parameters, or a disabled default."""
        return get_lens_correction_params(self._data) or LensCorrectionParams(enabled=False)

    @lens_correction.setter
    def lens_correction(self, value: LensCorrectionParams) -> None:
        self._set_parameter(value, get_lens_correction_params, set_lens_correction_params, "lens_correction")

    @property
    def crop(self) -> CropParams:
        """The last crop parameters, or a disabled default."""
        return get_crop_param(self._data) or CropParams(enabled=False)

    @crop.setter
    def crop(self, value: CropParams) -> None:
        self._set_parameter(value, get_crop_param, set_crop_param, "crop")

    @property
    def ruler(self) -> RulerParams:
        """The last ruler parameters, or a disabled default."""
        return get_ruler_param(self._data) or RulerParams(enabled=False)

    @ruler.setter
    def ruler(self, value: RulerParams) -> None:
        self._set_parameter(value, get_ruler_param, set_ruler_param, "ruler")

    def _set_parameter[T: PhotoParam](
        self,
        value: T,
        getter: Callable[[Photo], T | None],
        setter: Callable[[Photo, T], None],
        signal_name: str,
    ) -> None:
        old_value = getter(self._data) or type(value)(enabled=False)
        photo = self._data.model_copy(update={"params": self._data.params.copy()})
        setter(photo, value)
        new_value = getter(photo) or type(value)(enabled=False)
        self._set_field("params", photo.params)
        if old_value != new_value:
            getattr(self, f"on_{signal_name}_changed").emit(new_value)

    @property
    def ruler_points(self) -> list[Point2D]:
        """The ruler points in image coordinates (0, 1, or 2 items)."""
        if not self.ruler.enabled:
            return []
        return list(self.ruler.points)

    @ruler_points.setter
    def ruler_points(self, value: list[Point2D] | None) -> None:
        self.ruler = RulerParams(enabled=bool(value), points=tuple(value or ()))

    @property
    def metadata(self) -> dict[str, JsonValue]:
        """The photo metadata dictionary."""
        return self._data.metadata

    @metadata.setter
    def metadata(self, value: dict[str, JsonValue]) -> None:
        self._set_field("metadata", value)

    def metadata_value(self, key: str) -> JsonValue | None:
        """Return a metadata value, or None when the key is absent."""
        return self._data.metadata.get(key)

    def set_metadata_value(self, key: str, value: JsonValue | date | datetime | None) -> None:
        """Set, normalize, or remove one metadata value."""
        if isinstance(value, (date, datetime)):
            value = value.isoformat()
        if isinstance(value, str):
            value = value.strip()
            if not value:
                value = None
        metadata = self._data.metadata.copy()
        if value is None:
            metadata.pop(key, None)
        else:
            metadata[key] = value
        self._set_field("metadata", metadata)

    @property
    def name(self) -> str:
        """The name of the photo, derived from its image path."""
        return self.image_path.name

    @property
    def quadrat_corners(self) -> list[Point2D] | None:
        """The corners of the quadrat in the photo, if set."""
        if not self.crop.enabled:
            return None
        return list(self.crop.quadrat_as_tuple())

    @quadrat_corners.setter
    def quadrat_corners(self, value: list[Point2D] | None) -> None:
        self.crop = CropParams(enabled=value is not None, quadrat=tuple(value or ()))

    @property
    def camera_matrix(self) -> Matrix3x3 | None:
        """3x3 camera matrix or None."""
        if not self.lens_correction.enabled:
            return None
        return self.lens_correction.camera_matrix

    @camera_matrix.setter
    def camera_matrix(self, value: Matrix3x3 | None) -> None:
        old_model = self.lens_correction
        new_model = LensCorrectionParams.model_validate(
            {
                **old_model.model_dump(),
                "enabled": value is not None,
                "camera_matrix": value,
            }
        )
        self.lens_correction = new_model

    @property
    def distortion_coefficients(self) -> list[float] | None:
        """Sequence of distortion coefficients or None."""
        if not self.lens_correction.enabled:
            return None
        return self.lens_correction.coefficients

    @distortion_coefficients.setter
    def distortion_coefficients(self, value: list[float] | None) -> None:
        old_model = self.lens_correction
        new_model = LensCorrectionParams.model_validate(
            {
                **old_model.model_dump(),
                "enabled": value is not None,
                "coefficients": value,
            }
        )
        self.lens_correction = new_model
