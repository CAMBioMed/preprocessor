# Changelog


## [Unreleased]

- The labels tree shows CoralNet short codes and IDs, initially sorted by short code
  and then by numeric ID for labels without short codes. Click column headers to
  sort in either direction and drag column boundaries to resize.

- Import CoralNet labelset CSVs through Extra → Import CoralNet labelset, with one
  choice to keep existing information or overwrite supplied fields. Missing names
  are preserved and duplicate short codes are rejected before any changes.

- Label names are optional. Labels display their name, CoralNet short code, CoralNet ID,
  or label ID, in that order of availability.

- Application project/photo storage now uses the serialization `Project`/`Photo` schema.
  The obsolete legacy project schema is no longer loaded.




[Unreleased]: https://github.com/CAMBioMed/preprocessor/compare/v1.1.1...HEAD