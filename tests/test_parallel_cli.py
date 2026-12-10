"""The parallel CLI passes the tile format to every ndpi_tile_cropper_cli.py run.

These tests build the per-slide command and check argument handling; they start no JVM. The parallel CLI only
picks up `*.ndpi` files, which the synthetic TIFF slide can't stand in for, so an end-to-end parallel run is a
manual check (README, "Parallel runs in Zarr mode").
"""
import importlib.util
import os
import subprocess
import sys

import pytest

from conftest import SRC

PARALLEL_CLI = os.path.join(SRC, "ndpi_tile_cropper_parallel_cli.py")


@pytest.fixture(scope="module")
def parallel_module():
    spec = importlib.util.spec_from_file_location("ndpi_tile_cropper_parallel_cli", PARALLEL_CLI)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_cli(module, argv):
    cli = module.NDPITileCropperParallelCLI()
    cli.parse_args(argv)
    return cli


BASE = ["-d", "/in", "-s", "2048", "-l", "256"]
PNG_COMMAND = ["python", "ndpi_tile_cropper_cli.py", "-i", "/in/a.ndpi", "-o", "/out", "-s", "2048", "-l", "256",
               "-g", "INFO"]


def test_png_command_unchanged(parallel_module):
    cli = make_cli(parallel_module, BASE)
    assert cli.args.tile_format == "png"
    assert cli.build_command("/in/a.ndpi", "/out") == PNG_COMMAND


def test_png_flags_unchanged(parallel_module):
    cli = make_cli(parallel_module, BASE + ["-w", "-z", "-v"])
    assert cli.build_command("/in/a.ndpi", "/out") == PNG_COMMAND + ["-w", "-z", "-v"]


def test_zarr_passes_tile_format(parallel_module):
    cli = make_cli(parallel_module, BASE + ["--tile_format", "zarr", "-w"])
    assert cli.build_command("/in/a.ndpi", "/out") == PNG_COMMAND + ["-w", "--tile_format", "zarr"]


def test_zarr_passes_store_writers(parallel_module):
    cli = make_cli(parallel_module, BASE + ["--tile_format", "zarr", "--store-writers", "2"])
    assert cli.build_command("/in/a.ndpi", "/out")[-4:] == ["--tile_format", "zarr", "--store-writers", "2"]


def test_store_writers_ignored_in_png_mode(parallel_module):
    cli = make_cli(parallel_module, BASE + ["--store-writers", "2"])
    assert cli.build_command("/in/a.ndpi", "/out") == PNG_COMMAND


def run_parallel(args):
    return subprocess.run([sys.executable, PARALLEL_CLI] + args, cwd=SRC, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, universal_newlines=True, timeout=120)


def test_zarr_with_zip_refused_before_any_child(tmp_path):
    (tmp_path / "a.ndpi").write_bytes(b"not a slide")
    proc = run_parallel(["-d", str(tmp_path), "--tile_format", "zarr", "-z"])
    assert proc.returncode == 2, proc.stdout
    assert "--zip cannot be combined with --tile_format zarr" in proc.stdout
    assert "Started processing file" not in proc.stdout


def test_negative_store_writers_refused(tmp_path):
    proc = run_parallel(["-d", str(tmp_path), "--tile_format", "zarr", "--store-writers", "-1"])
    assert proc.returncode == 2, proc.stdout


def test_unknown_tile_format_refused(tmp_path):
    proc = run_parallel(["-d", str(tmp_path), "--tile_format", "tiff"])
    assert proc.returncode == 2, proc.stdout
