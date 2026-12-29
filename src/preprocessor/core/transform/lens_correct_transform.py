import cv2
import numpy as np

from preprocessor.core.message_reporter import NOOP_MESSAGE_REPORTER, MessageReporter
from preprocessor.core.progress_reporter import NOOP_PROGRESS_REPORTER, ProgressReporter
from preprocessor.core.serialization import get_lens_correction_params
from preprocessor.core.transform.image_transform import ImageTransformWorkItem
from preprocessor.core.types import ImageRGB


class LensCorrectTransform:
    name = "lens_correct"

    def __call__(
        self,
        item: ImageTransformWorkItem,
        /,
        *,
        messages: MessageReporter = NOOP_MESSAGE_REPORTER,
        progress: ProgressReporter = NOOP_PROGRESS_REPORTER,
    ) -> ImageTransformWorkItem:
        lens_correction = get_lens_correction_params(item.params)
        if lens_correction is None or not lens_correction.enabled:
            messages.info(
                "no_lens_correction_requested",
                "Lens correction skipped: no lens correction requested",
                step=self.name,
                image_id=item.id,
            )
            return item

        try:
            progress(0.0, "Computing parameters...")
            src = item.image.data
            h, w = src.shape[:2]

            # Try to obtain camera/distortion parameters
            raw_cam = lens_correction.camera_matrix or (
                (float(w), 0, float(w) / 2),
                (0, float(w), float(h) / 2),
                (0, 0, 1),
            )
            cam = np.array(raw_cam, dtype=np.float32)
            raw_coeff = lens_correction.coefficients or [0.0, 0.0, 0.0, 0.0, 0.0]
            coeff = np.array(list(raw_coeff), dtype=np.float32)

            # Compute optimal new camera matrix
            new_cam, _ = cv2.getOptimalNewCameraMatrix(
                cam,
                coeff,
                (w, h),
                1,
            )

            # Build remap matrices
            progress(0.1, "Computing remap matrices...")
            mapx, mapy = cv2.initUndistortRectifyMap(
                cam,
                coeff,
                None,  # None seems allowed
                new_cam,
                (w, h),
                cv2.CV_32FC1,
            )  # type: ignore[call-overload, ty:no-matching-overload]

            # Prepare destination image
            dst = np.empty_like(src)

            # Chunked remap to allow cancellation and progress updates
            chunk_h = max(32, min(256, h // 8 if h >= 8 else 1))
            rows_done = 0
            y = 0
            while y < h:
                progress(0.2 + 0.8 * (rows_done / float(h)), "Remapping...")

                y1 = min(h, y + chunk_h)
                sub_map1 = mapx[y:y1, :]
                sub_map2 = mapy[y:y1, :]

                remapped = cv2.remap(src, sub_map1, sub_map2, interpolation=cv2.INTER_LINEAR)
                dst[y:y1, ...] = remapped

                rows_done = y1
                y = y1

            progress(1.0)

            return ImageTransformWorkItem(
                id=item.id,
                image_path=item.image_path,
                image=ImageRGB.from_rgb_array(dst),
                params=item.params,
            )
        except Exception as e:
            messages.error(
                "lens_correction_failed",
                f"Lens correction failed: {e!s}",
                step=self.name,
                image_id=item.id,
            )
            return item
