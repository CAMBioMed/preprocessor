from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import cast
from uuid import UUID

import pytest
from pydantic import ValidationError

from preprocessor.core.serialization import CropParams, LensCorrectionParams, PhotoParam, RulerParams
from preprocessor.core.serialization.annotation_label import AnnotationLabel
from preprocessor.core.serialization.project import Project
from preprocessor.core.serialization.project_file import (
    ProjectFile,
    dumps_project,
    loads_project,
    read_project,
    write_project,
)

PROJECT_ID = "11111111-1111-1111-1111-111111111111"
FOLDER_ID = "22222222-2222-2222-2222-222222222222"
NESTED_FOLDER_ID = "44444444-4444-4444-4444-444444444444"
TOP_LEVEL_PHOTO_ID = "c" * 64
PHOTO_ID = "a" * 64
NESTED_PHOTO_ID = "b" * 64
RELATIVE_PHOTO_PATH = Path("photos/folder/originals/img001.jpg")
RELATIVE_TOP_LEVEL_PHOTO_PATH = Path("photos/top-level.jpg")


def photo_document(photo_id: str, relative_path: Path) -> dict[str, object]:
    """Return a photo payload for storage tests."""

    return {
        "id": photo_id,
        "image_path": str(relative_path),
        "width": 4000,
        "height": 3000,
        "metadata": {"shared": "photo", "photo_only": {"nested": "value"}},
        "quadrat": [
            {"x": 0.0, "y": 0.0},
            {"x": 10.0, "y": 0.0},
            {"x": 10.0, "y": 5.0},
            {"x": 0.0, "y": 5.0},
        ],
    }


def label_documents() -> list[dict[str, object]]:
    """Return ordered labels with known, unknown, and partially known CoralNet values."""

    return [
        {"id": PROJECT_ID, "name": "Corail é", "coralnet_short_code": " AC ", "coralnet_id": 42},
        {"id": FOLDER_ID, "name": "Unknown", "coralnet_short_code": None, "coralnet_id": None},
        {"id": NESTED_FOLDER_ID, "name": "Partial", "coralnet_short_code": None, "coralnet_id": 0},
        {
            "id": "33333333-3333-3333-3333-333333333333",
            "name": "Code only",
            "coralnet_short_code": "CO",
            "coralnet_id": None,
        },
    ]


def nested_project_document() -> dict[str, object]:
    """Return a representative nested project-file document."""

    return {
        "schema_version": 1,
        "project": {
            "id": PROJECT_ID,
            "name": "Example project",
            "labels": label_documents(),
            "metadata": {"shared": "project", "project_only": True},
            "photos": [photo_document(TOP_LEVEL_PHOTO_ID, RELATIVE_TOP_LEVEL_PHOTO_PATH)],
            "folders": [
                {
                    "id": FOLDER_ID,
                    "name": "Folder 1",
                    "metadata": {"shared": "folder", "folder_only": [1, 2]},
                    "photos": [photo_document(PHOTO_ID, RELATIVE_PHOTO_PATH)],
                    "folders": [
                        {
                            "id": NESTED_FOLDER_ID,
                            "name": "Nested folder",
                            "metadata": {"nested": True},
                            "photos": [photo_document(NESTED_PHOTO_ID, Path("photos/nested.jpg"))],
                            "folders": [],
                        },
                    ],
                },
            ],
        },
    }


def test_should_resolve_photo_paths_against_project_directory_when_project_is_loaded(tmp_path: Path) -> None:
    """Should resolve photo paths against the project directory when a project is loaded."""

    # Arrange
    project_json = json.dumps(nested_project_document())

    # Act
    project_file = loads_project(project_json, project_dir=tmp_path)

    # Assert
    assert project_file.project.photos[0].image_path == (tmp_path / RELATIVE_TOP_LEVEL_PHOTO_PATH).resolve()
    assert project_file.project.folders[0].photos[0].image_path == (tmp_path / RELATIVE_PHOTO_PATH).resolve()
    assert project_file.project.folders[0].folders[0].photos[0].image_path == (tmp_path / "photos/nested.jpg").resolve()


def test_should_emit_relative_path_metadata_quadrat_and_trailing_newline_when_project_is_dumped(tmp_path: Path) -> None:
    """Should emit relative path, metadata, quadrat, and trailing newline when a project is dumped."""

    # Arrange
    project_file = loads_project(json.dumps(nested_project_document()), project_dir=tmp_path)

    # Act
    project_json = dumps_project(project_file, project_dir=tmp_path)
    dumped = json.loads(project_json)
    loaded = loads_project(project_json, project_dir=tmp_path)

    # Assert
    assert loaded == project_file
    assert dumped["project"]["labels"] == label_documents()
    assert project_json.endswith("\n")
    assert not project_json.endswith("\n\n")
    top_level_photo = dumped["project"]["photos"][0]
    photo = dumped["project"]["folders"][0]["photos"][0]
    nested_photo = dumped["project"]["folders"][0]["folders"][0]["photos"][0]
    assert top_level_photo["image_path"] == str(RELATIVE_TOP_LEVEL_PHOTO_PATH)
    assert photo["image_path"] == str(RELATIVE_PHOTO_PATH)
    assert nested_photo["image_path"] == str(Path("photos/nested.jpg"))
    assert photo["width"] == 4000
    assert photo["height"] == 3000
    assert dumped["project"]["metadata"] == {"shared": "project", "project_only": True}
    assert dumped["project"]["folders"][0]["metadata"] == {"shared": "folder", "folder_only": [1, 2]}
    assert photo["metadata"] == {"shared": "photo", "photo_only": {"nested": "value"}}
    assert photo["quadrat"] == [
        {"x": 0.0, "y": 0.0},
        {"x": 10.0, "y": 0.0},
        {"x": 10.0, "y": 5.0},
        {"x": 0.0, "y": 5.0},
    ]


def test_should_create_parent_and_round_trip_equal_model_when_project_is_written_and_read(tmp_path: Path) -> None:
    """Should create parents and round-trip an equal model when a project is written and read."""

    # Arrange
    project_file = loads_project(json.dumps(nested_project_document()), project_dir=tmp_path)
    output_path = tmp_path / "missing" / "nested" / "project.json"

    # Act
    write_project(project_file, output_path)
    loaded = read_project(output_path)

    # Assert
    assert output_path.exists()
    assert loaded == project_file


def test_should_surface_validation_error_when_project_json_is_malformed() -> None:
    """Should surface a validation error when project JSON is malformed."""

    # Arrange
    project_json = "{not json"

    # Act / Assert
    with pytest.raises(ValidationError):
        loads_project(project_json)


def test_should_surface_validation_error_when_project_schema_is_invalid() -> None:
    """Should surface a validation error when a project schema is invalid."""

    # Arrange
    project_json = json.dumps({"schema_version": 2, "project": {}})

    # Act / Assert
    with pytest.raises(ValidationError):
        loads_project(project_json)


def test_should_surface_os_error_when_project_file_is_missing(tmp_path: Path) -> None:
    """Should surface an OS error when a project file is missing."""

    # Arrange
    missing_path = tmp_path / "missing.json"

    # Act / Assert
    with pytest.raises(FileNotFoundError):
        read_project(missing_path)


def test_should_return_project_file_json_when_project_is_dumped(tmp_path: Path) -> None:
    """Should return project-file JSON when a project is dumped."""

    # Arrange
    project_file = ProjectFile.model_validate(nested_project_document(), context={"project_dir": tmp_path})

    # Act
    project_json = dumps_project(project_file, project_dir=tmp_path)

    # Assert
    assert json.loads(project_json)["schema_version"] == 1


def test_should_round_trip_project_json_when_project_methods_are_used(tmp_path: Path) -> None:
    """Should round-trip project JSON when Project methods are used."""

    # Arrange
    project = loads_project(
        json.dumps(nested_project_document()),
        project_dir=tmp_path,
    ).project

    # Act
    project_json = project.to_json(project_dir=tmp_path)
    loaded = Project.from_json(project_json, project_dir=tmp_path)

    # Assert
    dumped = json.loads(project_json)
    assert dumped["photos"][0]["image_path"] == str(RELATIVE_TOP_LEVEL_PHOTO_PATH)
    assert dumped["labels"] == [
        {key: value for key, value in label.items() if value is not None} for label in label_documents()
    ]
    assert loaded == project


@pytest.mark.parametrize(
    "param",
    [
        CropParams(),
        CropParams(enabled=True),
        LensCorrectionParams(),
        LensCorrectionParams(enabled=True),
        RulerParams(),
        RulerParams(enabled=True),
    ],
)
def test_should_preserve_parameter_type_and_defaults_when_project_is_saved(tmp_path: Path, param: PhotoParam) -> None:
    """Should preserve parameter type and defaults when a project is saved."""
    # Arrange
    project = loads_project(json.dumps(nested_project_document()), project_dir=tmp_path).project
    project.photos[0].params = [param]
    project_path = tmp_path / "parameters.pbproj"

    # Act
    project.save_to_file(project_path)
    loaded = Project.load_from_file(project_path)

    # Assert
    assert loaded.photos[0].params == [param]
    assert type(loaded.photos[0].params[0]) is type(param)


def test_should_create_parent_and_round_trip_project_when_project_is_saved(tmp_path: Path) -> None:
    """Should create parents and round-trip a project when it is saved."""

    # Arrange
    project = loads_project(
        json.dumps(nested_project_document()),
        project_dir=tmp_path,
    ).project
    project_path = tmp_path / "missing" / "project.json"

    # Act
    project.save_to_file(project_path)
    loaded = Project.load_from_file(project_path)

    # Assert
    assert project_path.exists()
    assert loaded == project


def test_should_load_empty_labels_when_version_one_file_omits_labels(tmp_path: Path) -> None:
    """Should load empty labels when a version-one file omits labels."""

    # Arrange
    document = nested_project_document()
    del cast("dict[str, object]", document["project"])["labels"]
    project_path = tmp_path / "legacy.json"
    project_path.write_text(json.dumps(document), encoding="utf-8")

    # Act
    loaded = read_project(project_path)
    dumped = json.loads(dumps_project(loaded))

    # Assert
    assert loaded.schema_version == 1
    assert loaded.project.labels == []
    assert dumped["project"]["labels"] == []


def test_should_round_trip_appended_label_when_default_list_was_omitted(tmp_path: Path) -> None:
    """Should round-trip an appended label when the default list was omitted."""

    # Arrange
    document = nested_project_document()
    del cast("dict[str, object]", document["project"])["labels"]
    project = loads_project(json.dumps(document), project_dir=tmp_path).project
    label = AnnotationLabel(id=UUID(PROJECT_ID), name="Corail é")
    project.labels.append(label)
    project_path = tmp_path / "appended.json"

    # Act
    project_json = project.to_json(project_dir=tmp_path)
    json_loaded = Project.from_json(project_json, project_dir=tmp_path)
    project.save_to_file(project_path)
    file_loaded = Project.load_from_file(project_path)

    # Assert
    assert json.loads(project_json)["labels"] == [{"id": PROJECT_ID, "name": "Corail é"}]
    assert json_loaded == project
    assert json_loaded.labels == [label]
    assert file_loaded == project
    assert file_loaded.labels == [label]


def test_should_write_inherited_photo_metadata_to_csv(tmp_path: Path) -> None:
    """Should write inherited photo metadata to CSV."""

    # Arrange
    project = loads_project(
        json.dumps(nested_project_document()),
        project_dir=tmp_path,
    ).project
    project.metadata = {"partner": "Project partner"}
    project.photos[0].metadata = {"filename": "top.jpg", "camera": "Top camera"}
    project.folders[0].metadata = {"partner": "Folder partner"}
    project.folders[0].photos[0].metadata = {"filename": "folder.jpg"}
    csv_path = tmp_path / "export" / "metadata.csv"

    # Act
    project.write_to_csv_file(csv_path)

    # Assert
    with csv_path.open(newline="", encoding="utf-8") as csv_file:
        rows = list(csv.reader(csv_file))
    assert rows[0][:3] == ["Name", "Date", "Partner"]
    assert rows[1][0:3] == ["top.jpg", "", "Project partner"]
    assert rows[1][11] == "Top camera"
    assert rows[2][0:3] == ["folder.jpg", "", "Folder partner"]
