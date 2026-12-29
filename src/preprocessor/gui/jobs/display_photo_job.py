from preprocessor.core.serialization import Photo
from preprocessor.core.transform.lens_correct_transform import LensCorrectTransform
from preprocessor.core.transform.transform_image import transform_image
from preprocessor.core.types import ImageRGB
from preprocessor.gui.jobs.qjobs import QJob


class DisplayPhotoJob(QJob):
    """Job that applies the transformations to the photo to display it."""

    photo: Photo

    def __init__(self, photo: Photo) -> None:
        super().__init__(name=photo.image_path.name)
        self.photo = photo

    def process(self) -> ImageRGB | None:
        self.update_status("Displaying...")

        return transform_image(
            self.photo.image_path,
            self.photo,
            None,
            transforms=[
                LensCorrectTransform(),
                # NOTE: We don't do PerspectiveCropTransform, because we want to display the image uncropped
            ],
            messages=self.reporter,
            progress=self.reporter,
        )
