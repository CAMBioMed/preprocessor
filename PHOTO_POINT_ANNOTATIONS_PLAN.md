# Per-photo points and per-point annotations

## Context

Add project-file persistence for annotation points belonging to photos, the inverse `Photo.points` set, and multiple annotations per point. Implement `Annotator` and `AnnotationSnapshot`, including non-null provenance references, as explicitly selected by the user. The user also selected typed foreign-key fields instead of literal Kotlin object references; retain the application's direct `Project` JSON API and the separate version-1 `ProjectFile` API.

## Approach

Step 2 depends on step 1. Step 3 is independent of steps 1–2; step 4 integrates both branches. Keep these changes in the existing serialization package.

### 1. Add shared photo identifiers and hashable annotation points

- In `src/preprocessor/core/serialization/types.py`, add `PhotoId = Annotated[str, AfterValidator(_validate_photo_id)]`, with `_validate_photo_id(value: str) -> str` containing the current `Photo.validate_photo_id` behavior: reject values for which `not value.strip()` with `ValueError("Photo ID must be non-blank.")`, otherwise return `value.lower()` without trimming. Keep the existing lens aliases unchanged.
- Change `Photo.id` to `PhotoId` and remove its now-obsolete `validate_photo_id` method. This is the only existing method removal; LSP found no callers. The runtime/public identifier remains a string, with unchanged normalization and validation.
- Create `src/preprocessor/core/serialization/annotation_point.py` with `AnnotationPoint(BaseModel)`, `ConfigDict(extra="forbid", frozen=True)`, and required fields `id: UUID`, `photo_id: PhotoId`, `x: int`, `y: int`. No equivalent record exists. Caller-supplied UUIDs follow `AnnotationLabel`; coordinates use Pydantic's ordinary integer validation and are measured from the photo's top-left. Do not invent nonnegative, image-bounds, or confidence-related coordinate restrictions.
- Points are immutable value records so they can be elements of a Python set without unstable hashes. To move a point, replace the old record in its owning set, retaining its UUID. Do not add a custom ID-only equality/hash implementation.

### 2. Make each photo own its point set

- Add `Photo.points: set[AnnotationPoint] = Field(default_factory=set, ...)`. This is the canonical point storage and the inverse of `AnnotationPoint.photo_id`; no separate project-level `points` table or circular `point.photo` object property is needed.
- Add an after-model validator `Photo.validate_annotation_points(self) -> Self`. For every point, require `point.photo_id == self.id`; report `ValueError(f"point {point.id} belongs to photo {point.photo_id}, not {self.id}")` for a mismatch. Reject different point records with the same UUID using `ValueError(f"duplicate point id: {point.id}")`. Identical repeats within one photo collapse under the requested set semantics.
- Add `Photo.serialize_points(self, points: set[AnnotationPoint]) -> list[AnnotationPoint]` as an always-active field serializer. Return records sorted by `point.id` for deterministic JSON and Python dumps. Returning a list also avoids Python-mode dumping of a set of models into an unhashable set of dictionaries. Leave the existing `params` serializer unchanged.
- Missing `points` yields an independent empty set. Explicit null, invalid record shapes, invalid UUIDs, fractional coordinates, and unknown fields are validation errors. Points at `(0, 0)`, negative coordinates, and coordinates beyond current dimensions remain valid integers.

### 3. Add annotations and complete provenance records

Create one Pydantic model per module; no equivalent entities currently exist. Follow `AnnotationLabel`'s `extra="forbid"`, assignment validation, UUID fields, and member-level caller-facing documentation except for the deliberately frozen point record.

| New module under `src/preprocessor/core/serialization/` | Class | Required fields | Fields defaulting to `None` |
| --- | --- | --- | --- |
| `annotator.py` | `Annotator` | `id: UUID`, `name: str`, `is_machine: bool` | none |
| `annotation_snapshot.py` | `AnnotationSnapshot` | `id: UUID`, `date: datetime`, `source: AnyUrl` | none |
| `annotation.py` | `Annotation` | `id: UUID`, `point_id: UUID`, `label_id: UUID` | `date: datetime \| None`, `confidence: FiniteFloat \| None`, `annotator_id: UUID \| None`, `snapshot_id: UUID \| None` |

- `AnyUrl` is Pydantic's scheme-generic URI type, not `HttpUrl`: source identifiers must support HTTPS, file, URN, and custom schemes. No network access or filesystem existence checks occur. A source must be an absolute URI accepted by that type; reject malformed/relative sources.
- Datetimes use normal Pydantic ISO-8601 parsing/serialization; accept naive and timezone-aware values without assigning a timezone. Snapshot date is required, annotation date is unknown when omitted or null.
- Confidence must be finite to prevent lossy NaN/infinity JSON round trips. Do not enforce an unspecified `[0, 1]` bound; preserve zero and other finite values.
- Preserve annotator names, including Unicode, empty values, and whitespace; do not generate IDs, infer human/machine status, or auto-create provenance records.
- Multiple annotations may reference the same point and the same label. UUID uniqueness, not `(point_id, label_id)`, determines annotation identity.

### 4. Integrate project ownership and reference validation

- Add independent empty-list fields to `Project`: `annotations: list[Annotation]`, `annotators: list[Annotator]`, and `snapshots: list[AnnotationSnapshot]`. Keep `labels`, photos, folders, and both existing persistence APIs.
- Extend `Project.validate_unique_identifiers(self) -> Self` rather than adding a second competing project validator. Preserve the existing label/folder/photo duplicate checks. Collect UUID sets for points and each new entity type; use those same sets for uniqueness and foreign-key membership rather than allocating object-reference registries. Traverse points through `iter_photos()`, including arbitrarily nested folders, call each photo's `validate_annotation_points()` to catch in-place set mutations, and reject point UUID reuse anywhere in the project with `duplicate point id: {id}`.
- Validate duplicate UUIDs within each new entity collection with the exact existing-style errors `duplicate annotation id: {id}`, `duplicate annotator id: {id}`, and `duplicate snapshot id: {id}`. Entity types have separate primary-key namespaces, as existing labels/folders/projects do; do not add cross-type UUID collision rejection.
- After indexing every collection, validate annotation foreign keys. Use `unknown point id: {id}`, `unknown label id: {id}`, `unknown annotator id: {id}`, and `unknown snapshot id: {id}` for absent targets. Check nullable references only when non-null. Forward references in array order are valid because indexing precedes these checks.
- Add `Project.serialize_project(self, handler: SerializerFunctionWrapHandler) -> dict[str, object]` with `@model_serializer(mode="wrap")`. Run `self.validate_unique_identifiers()` before returning the handler's output unchanged (cast its result for the return annotation). This is necessary because existing lists/sets can be mutated in place without Pydantic assignment validation. All direct/model/versioned serialization routes must reject dangling references or conflicting IDs instead of writing an unreadable project. Document serialization-time `PydanticSerializationError`; do not suppress it or silently drop/cascade related records.
- Use only shared foreign keys in the file; the canonical shape is photo-local `points` arrays and project-local `annotations`, `annotators`, and `snapshots` arrays. For example, an annotation references `point_id` and `label_id`, not embedded point/label objects. Do not add object-resolution caches, private back-references, or redundant mutable relationship indexes.
- Export `AnnotationPoint`, `Annotation`, `Annotator`, `AnnotationSnapshot`, and `PhotoId` from `src/preprocessor/core/serialization/__init__.py` alongside existing models/types.
- Missing new collections are empty; explicit null is invalid. Retain `ProjectFile.schema_version == 1` for the additive schema. Retain direct-project `exclude_defaults=True` and versioned-document full-default serialization, existing relative image paths, and trailing-newline behavior.
- The GUI already holds/saves these models without reconstructing project fields. Do not add annotation editing controls or new Qt model types; demonstrate existing open/save preserves the new data through a focused adapter test.

## Critical files & anchors

- `src/preprocessor/core/serialization/annotation_label.py` — existing model convention: caller-supplied UUIDs, forbidden extras, assignment validation, nullable defaults, and member-level descriptions.
- `src/preprocessor/core/serialization/photo_container.py` — `iter_photos`: existing traversal includes top-level photos and all nested folders; use it instead of writing another recursive walk.
- `src/preprocessor/core/serialization/project_file.py` — `loads_project`/`dumps_project` and `read_project`/`write_project`: wrapper persistence delegates to the same `Project`, so reference validation must live in the model rather than only direct-project convenience methods.
- `src/preprocessor/gui/model/_q_model.py` — `_set_field`: mutates the existing Pydantic instance; keep the new schema nonrecursive to preserve normal model equality, copying, and dirty checks.
- `tests/preprocessor/core/serialization/test_storage.py` — `nested_project_document` and direct/versioned round-trip tests: extend these established fixture and equality patterns.

## Verification

Run from the repository root after implementation is complete. Use `nix develop path:$PWD -c` for the established toolchain; the tests must not require source photos, external services, or annotation imports. No GUI surface is being added, so the existing Qt adapter open/save test is the integration boundary.

### Focused behavior coverage

Use existing Arrange/Act/Assert comments, `test_should_X_when_Y` names, and matching human-readable test docstrings.

1. Add `tests/preprocessor/core/serialization/test_annotation_point.py`:
   - Validate caller UUIDs, uppercase photo-ID normalization without trimming, integer coordinates including zero/negative/out-of-bounds values, ordinary numeric-string coercion, and JSON round trips.
   - Reject missing fields, invalid UUIDs, blank photo IDs, fractional coordinates, null required values, and extras.
   - Prove points work as set elements, identical values deduplicate, and assigning to a frozen point raises `ValidationError` without changing the existing set member.
2. Extend `tests/preprocessor/core/serialization/test_Photo.py`:
   - Include `points` in the existing `fields_and_values` matrix, with matching `photo_id="test_photo"` values.
   - Prove independent empty-set defaults for omitted/empty points, array-to-set loading, deterministic UUID-sorted JSON output, and Python-mode `model_dump` followed by `Photo.model_validate` with nonempty points.
   - Reject explicit null, incorrect owners, and differing records sharing a point UUID. Confirm the pre-existing ID normalization and parameter-copy cases remain green.
3. Add `test_annotation.py`, `test_annotator.py`, and `test_annotation_snapshot.py` under the same test directory:
   - Exercise all required fields and rejected missing/null/extra/invalid values using the same model patterns as `test_annotation_label.py`.
   - Annotation optionals omitted or explicitly null become `None`; preserve zero confidence, finite confidence outside `[0, 1]`, naive dates, and timezone-aware instants. Reject NaN and both infinities.
   - Preserve human and machine flags, Unicode/untrimmed names, snapshot date, and URI values through JSON. Include `https://coralnet.ucsd.edu/source/1/`, `file:///tmp/annotations.csv`, `urn:uuid:11111111-1111-1111-1111-111111111111`, and `coralnet:source/1`; reject `relative/path` and malformed `http://`.
4. Extend `tests/preprocessor/core/serialization/test_project_models.py`:
   - Build annotated documents by extending its existing `project_document()` helper rather than adding shared application fixtures.
   - Load points on both a top-level photo and a deeply nested photo; allow two distinct annotations on one point, including two using the same label, with full provenance on one and null provenance on the other.
   - Check missing versus empty collections, independent defaults, and rejection of null collections.
   - Parameterize duplicate IDs for points (within one photo and across photos/folders), annotations, annotators, and snapshots. Preserve existing duplicate label/photo/folder checks. Identical repeated point rows within one photo collapse; differing rows sharing the ID fail.
   - Parameterize unknown point/label/annotator/snapshot IDs and mismatched point owners. Exercise both direct `Project.model_validate` and wrapped `ProjectFile.model_validate` boundaries.
5. Extend `tests/preprocessor/core/serialization/test_storage.py`:
   - Use a local `annotated_project_document()` helper based on its existing `nested_project_document()`. Include top-level/nested point ownership, repeated annotations per point, full human/machine provenance records, timestamps, zero confidence, and null fields.
   - Round-trip equal models through all four pairs: `Project.to_json/from_json`, `Project.save_to_file/load_from_file`, `dumps_project/loads_project`, and `write_project/read_project`.
   - Assert the actual JSON has photo-local point arrays with `photo_id` and project-local annotation/provenance arrays with UUID foreign keys; it never duplicates related objects. Preserve relative image paths, version 1, and the versioned trailing newline.
   - Start from omitted defaults, then add a point with `photo.points.add(...)` and append annotations/provenance lists. Direct JSON must include these records despite `exclude_defaults=True`.
   - Remove a referenced point/label/annotator/snapshot in place, or introduce conflicting IDs in place, then assert both direct and versioned serialization raise `PydanticSerializationError` matching the reference/duplicate diagnostic. For each file-save API, a dangling reference must leave a pre-existing sentinel file unchanged.
   - Load a version-1 document without any new fields and preserve its existing labels/photos/parameters through save/reopen.
6. Extend `tests/preprocessor/gui/model/test_QProjectModel.py::test_should_save_and_reopen_direct_project_when_project_is_persisted` with points, annotations, and full provenance, including a point in a serialized folder. Observe equal `_data`, restored `Photo.points`, unchanged transient path initialization, and clean reopened state; no new widgets or Qt wrappers.
7. Extend `tests/preprocessor/core/serialization/test_types.py` with direct `PhotoId` validation matching existing `Photo.id` behavior.

### Commands and expected results

The focused behavior command must pass all old and new cases:

```sh
QT_QPA_PLATFORM=offscreen nix develop path:$PWD -c uv run pytest --no-cov \
  tests/preprocessor/core/serialization/test_annotation_point.py \
  tests/preprocessor/core/serialization/test_annotation.py \
  tests/preprocessor/core/serialization/test_annotator.py \
  tests/preprocessor/core/serialization/test_annotation_snapshot.py \
  tests/preprocessor/core/serialization/test_annotation_label.py \
  tests/preprocessor/core/serialization/test_Photo.py \
  tests/preprocessor/core/serialization/test_project_models.py \
  tests/preprocessor/core/serialization/test_storage.py \
  tests/preprocessor/core/serialization/test_types.py \
  tests/preprocessor/gui/model/test_QPhotoModel.py \
  tests/preprocessor/gui/model/test_QProjectModel.py
```

Static checks must complete without new diagnostics on the affected package and focused tests:

```sh
nix develop path:$PWD -c uv run ruff check \
  src/preprocessor/core/serialization \
  tests/preprocessor/core/serialization \
  tests/preprocessor/gui/model/test_QProjectModel.py
nix develop path:$PWD -c uv run ruff format --check \
  src/preprocessor/core/serialization \
  tests/preprocessor/core/serialization \
  tests/preprocessor/gui/model/test_QProjectModel.py
nix develop path:$PWD -c uv run ty check \
  src/preprocessor/core/serialization \
  tests/preprocessor/core/serialization \
  tests/preprocessor/gui/model/test_QProjectModel.py
nix develop path:$PWD -c uv run mypy \
  src/preprocessor/core/serialization \
  tests/preprocessor/core/serialization \
  tests/preprocessor/gui/model/test_QProjectModel.py
```

Packaging, entry points, generated Qt sources, and the GUI surface are unchanged; no build regeneration or manual annotation-editor smoke test is required.

## Assumptions & contingencies

- User-selected scope: implement complete annotator/snapshot models and non-null provenance now.
- User-selected relationship API: typed foreign-key fields, not literal Kotlin object references.
- Keep the existing project-file APIs and version-1 compatibility for documents without the new collections.
- If `nix develop` is unavailable, use the same `uv` commands through mise's configured toolchain; do not change dependencies or toolchain files.
