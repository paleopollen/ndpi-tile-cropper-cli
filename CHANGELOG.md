# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- `--tile_format zarr`: one Zarr v3 tile store per slide (`<output_dir>/<slide>.zarr`, palyim-io tile store) instead
  of the PNG tree, with resume, missing-plane reruns and a non-zero exit status on failures. Options
  `--store-writers` and `--store-tiles-per-shard`. [#117](https://github.com/paleopollen/palyim-issues/issues/117)
- Per-phase timings in the log at the end of every run, and `--timings-json`. [#117](https://github.com/paleopollen/palyim-issues/issues/117)
- `--tile_format` and `--store-writers` in the parallel CLI, passed to every slide's run; `--zip` with Zarr is refused
  before any slide starts. README: memory sizing for parallel Zarr runs (JVM heap cap, shard buffers).
  [#117](https://github.com/paleopollen/palyim-issues/issues/117)
- Tests (pytest, run inside the image) on a synthetic ImageJ hyperstack TIFF: Zarr vs PNG pixels, resume, read
  failures, signals, flag prefixes. [#117](https://github.com/paleopollen/palyim-issues/issues/117)

### Changed
- Update Zenodo URL in the README.
- Document that Apple Silicon Docker usage requires `--platform linux/amd64` via Rosetta.
- Demote per-tile completion logs to DEBUG to avoid corrupting tqdm progress output.
- Remove ineffective `JAVA_OPTS` usage from the parallel CLI.
- Docker images on `python:3.12-slim-bookworm` with numpy 1.26.4, pinned through `constraints.txt`, plus
  palyim-io[zarr] 0.1.2 from its release wheel, which the Docker workflow downloads. PNG output is unchanged. [#117](https://github.com/paleopollen/palyim-issues/issues/117)

### Fixed
- Build error due to base image changing. [#81](https://github.com/paleopollen/palyim-issues/issues/81)
- Issue related to low tile cropping throughput. [#87](https://github.com/paleopollen/palyim-issues/issues/87)
- Silent tile decode failures no longer count as completed tiles; abort after consecutive failures and exit non-zero.
- Cleaner SIGINT/SIGTERM handling so reader/JVM cleanup does not raise noisy secondary errors.
- `--tile_format zarr`: a SIGINT/SIGTERM that arrives while the slide or the store is opening now stops the crop
  before any read (store left incomplete, exit 1); before, it was only acted on after the whole slide was cropped.
  [#117](https://github.com/paleopollen/palyim-issues/issues/117)

## [1.2.0] - 2025-04-22

### Added
- CITATION.cff file. [#72](https://github.com/paleopollen/palyim-issues/issues/72)

## [1.1.1] - 2025-02-04

### Fixed
- Filename splitting code to handle multiple dots in the filename. 

## [1.1.0] - 2025-01-22

### Changed

- README to include Zenodo status badge. [#50](https://github.com/paleopollen/palyim-issues/issues/50)
- Filename splitting code to handle multiple dots in the filename. [#67](https://github.com/paleopollen/palyim-issues/issues/67)

## [1.0.0] - 2024-12-16

### Added

- Basic features of NDPI Tile Cropper CLI. [#28](https://github.com/paleopollen/palyim-issues/issues/28), [#32](https://github.com/paleopollen/palyim-issues/issues/32), [#42](https://github.com/paleopollen/palyim-issues/issues/42), [#44](https://github.com/paleopollen/palyim-issues/issues/44), [#49](https://github.com/paleopollen/palyim-issues/issues/49), [#53](https://github.com/paleopollen/palyim-issues/issues/53), [#55](https://github.com/paleopollen/palyim-issues/issues/55), [#57](https://github.com/paleopollen/palyim-issues/issues/57), [#56](https://github.com/paleopollen/palyim-issues/issues/56) 
- This CHANGELOG.md file. [#62](https://github.com/paleopollen/palyim-issues/issues/62)

### Changed

- Code cleanup and other improvements. [#62](https://github.com/paleopollen/palyim-issues/issues/62)

[unreleased]: https://github.com/paleopollen/ndpi-tile-cropper-cli/compare/v1.2.0...HEAD
[1.2.0]: https://github.com/paleopollen/ndpi-tile-cropper-cli/compare/v1.1.1...v1.2.0
[1.1.1]: https://github.com/paleopollen/ndpi-tile-cropper-cli/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/paleopollen/ndpi-tile-cropper-cli/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/paleopollen/ndpi-tile-cropper-cli/releases/tag/v1.0.0
