#  Copyright 2024 The Board of Trustees of the University of Illinois. All Rights Reserved.
#
#  Licensed under the terms of Apache License, Version 2.0 (the "License");
#  you may not use this file except in compliance with the License.
#  The License is included in the distribution as LICENSE file.
#  You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
#  Unless required by applicable law or agreed to in writing, software
#  distributed under the License is distributed on an "AS IS" BASIS,
#  WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#  See the License for the specific language governing permissions and
#  limitations under the License.

import argparse
import concurrent.futures
import logging
import os
import signal
import subprocess
import threading
from tqdm import tqdm


class NDPITileCropperParallelCLI(object):
    """Parallel Command line interface for NDPI Tile Cropper. This works on a directory of NDPI files
    (not recursively)."""

    def __init__(self):
        """Initialize an NDPITileCropperParallelCLI instance."""
        self.parser = self._create_parser()
        self.args = None
        self._stop_requested = False
        self._active_procs = set()
        self._procs_lock = threading.Lock()
        signal.signal(signal.SIGINT, self._handle_stop_signal)
        signal.signal(signal.SIGTERM, self._handle_stop_signal)

    def _handle_stop_signal(self, signum, frame):
        """Forward SIGINT/SIGTERM to child CLIs so one docker kill -s INT stops the run."""
        self._stop_requested = True
        logger = logging.getLogger("ndpi_tile_cropper_parallel_cli.py")
        logger.info("Received signal: {}; forwarding to child processes.".format(signum))
        with self._procs_lock:
            procs = list(self._active_procs)
        for proc in procs:
            try:
                if proc.poll() is None:
                    proc.send_signal(signum)
            except OSError as e:
                logger.debug("Could not signal child pid {}: {}".format(proc.pid, e))

    def parse_args(self, argv=None):
        """Parse the command line arguments."""
        self.args = self.parser.parse_args(argv)
        if self.args.tile_format == 'zarr' and self.args.zip:
            # Each child would refuse this too (exit 2); refuse once, before any child starts.
            self.parser.error("--zip cannot be combined with --tile_format zarr: the store is already a few large files.")
        if self.args.store_writers < 0:
            self.parser.error("--store-writers must be >= 0")

    def print_args(self):
        if self.args.verbose:
            """Print the command line arguments."""
            print("\nArguments\tValues")
            print("======================")
            for key, value in self.args.__dict__.items():
                print(key, ":", value)
            print("======================\n")

    @staticmethod
    def _create_parser():
        """Create a parser for the command line arguments."""
        parser = argparse.ArgumentParser(
            description='Crop and generate tile images from an NDPI format image file using parallel processing.')
        parser.add_argument(
            '--input-dir', '-d',
            nargs='?', default=None, required=True,
            help='Path to the input NDPISlide directory. E.g., data/NDPI')
        parser.add_argument(
            '--output-dir', '-o',
            nargs='?', default=None, required=False,
            help='Path to the output directory. E.g., data/NDPI/NDPI_1_tiles. If no output directory path is provided, '
                 'the program will create a directory using the input file\'s name and save the tiles in that '
                 'directory.')
        parser.add_argument(
            '--tile_size', '-s',
            type=int,
            default=1024,
            required=False,
            help='Size of the tiles to crop. Only square tiles are supported at present.')
        parser.add_argument(
            '--tile_overlap', '-l',
            type=int,
            default=0,
            required=False,
            help='Overlap of the tiles in pixels.')
        parser.add_argument(
            '--num_processes', '-n',
            type=int,
            default=8,
            help='Number of processes to use for parallel processing.')
        parser.add_argument(
            '--overwrite', '-w',
            action='store_true',
            help='Overwrite existing tiles.')
        parser.add_argument(
            '--tile_format',
            default='png',
            choices=['png', 'zarr'],
            help='Format of the tiles, passed to every ndpi_tile_cropper_cli.py run. png (default): one PNG per '
                 'focal plane under <output_dir>/<slide>/. zarr: one Zarr v3 tile store <output_dir>/<slide>.zarr '
                 'per slide; not combinable with --zip. Each Zarr run holds one shard in memory (~0.4-0.5 GiB at '
                 '2048 px) on top of its JVM, so size --num_processes for memory; see the README.')
        parser.add_argument(
            '--store-writers',
            type=int,
            default=0,
            help='Zarr mode: writer processes per slide, passed to every ndpi_tile_cropper_cli.py run (default 0). '
                 'Each writer adds one shard buffer in /dev/shm plus up to ~1 GB while it writes, per slide.')
        parser.add_argument(
            '--zip', '-z',
            action='store_true',
            help='Zip the tiles output directory and remove the tiles directory. Unzip the tiles directory zip file, if it exists, before starting with the tiles creation.')
        parser.add_argument(
            '--log-level', '-g',
            type=str,
            nargs='?',
            default='INFO',
            choices=['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'],
            help='Set the logging level.')
        parser.add_argument(
            '--verbose', '-v',
            action='store_true',
            help='Display more details.')

        return parser

    def _get_input_files(self):
        """Get the input files."""
        input_files = []
        for file in os.listdir(self.args.input_dir):
            if file.endswith(".ndpi"):
                input_files.append(os.path.join(self.args.input_dir, file))
        return input_files

    def build_command(self, input_file, output_dir):
        """The ndpi_tile_cropper_cli.py command for one slide. PNG mode passes exactly the flags it always did."""
        command = ["python", "ndpi_tile_cropper_cli.py", "-i", input_file, "-o", output_dir, "-s", str(self.args.tile_size),
                   "-l", str(self.args.tile_overlap), "-g", str(self.args.log_level)]

        if self.args.overwrite:
            command.append("-w")
        if self.args.zip:
            command.append("-z")
        if self.args.verbose:
            command.append("-v")
        if self.args.tile_format == 'zarr':
            command += ["--tile_format", "zarr"]
            if self.args.store_writers:
                command += ["--store-writers", str(self.args.store_writers)]
        return command

    def __process_file(self, input_file):
        """Process a file."""
        if self._stop_requested:
            raise RuntimeError("Stop requested; skipping {}".format(input_file))

        logger.info("Started processing file: {}".format(input_file))
        if self.args.output_dir:
            output_dir = self.args.output_dir
        else:
            output_dir = os.path.splitext(input_file)[0] + "_tiles"
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

        command = self.build_command(input_file, output_dir)

        proc = subprocess.Popen(command)
        with self._procs_lock:
            self._active_procs.add(proc)
        try:
            returncode = proc.wait()
        finally:
            with self._procs_lock:
                self._active_procs.discard(proc)

        logger.info("CompletedProcess(args={!r}, returncode={})".format(command, returncode))
        # Only treat stop as failure when the child did not exit successfully.
        # A signal can arrive after wait() returns 0; that must not mark success
        # as failed.
        if returncode != 0:
            if self._stop_requested:
                raise RuntimeError("Stop requested while processing {}".format(input_file))
            raise RuntimeError(
                "ndpi_tile_cropper_cli.py failed for {} with exit code {}".format(
                    input_file, returncode
                )
            )
        logger.info("Finished processing file: {}".format(input_file))

    def process_files_in_parallel(self):
        """Process the files in parallel with progress tracking."""
        logger.info("Started processing files in parallel")
        if self.args.tile_format == 'png' and self.args.store_writers:
            logger.warning("--store-writers applies to --tile_format zarr only; ignored in PNG mode.")
        input_files = self._get_input_files()
        failed = 0

        with concurrent.futures.ThreadPoolExecutor(max_workers=self.args.num_processes) as executor:
            # Submit all tasks and collect futures
            futures = [executor.submit(self.__process_file, input_file) for input_file in input_files]

            # Wait for all tasks to complete with progress bar
            with tqdm(total=len(futures), desc="Processing files", unit="file") as pbar:
                for future in concurrent.futures.as_completed(futures):
                    try:
                        future.result()  # This will raise any exceptions that occurred
                    except Exception as e:
                        failed += 1
                        logger.error(f"Error processing file: {e}")
                    pbar.update(1)

        logger.info("Finished processing files in parallel")
        if self._stop_requested:
            logger.error("Parallel processing stopped by signal.")
            raise SystemExit(1)
        if failed:
            logger.error("{} file(s) failed during parallel processing.".format(failed))
            raise SystemExit(1)


if __name__ == '__main__':
    # Create an instance of the CLI and parse the arguments
    cli = NDPITileCropperParallelCLI()
    cli.parse_args()
    cli.print_args()

    # Set up logging
    logging.basicConfig(format='%(asctime)s %(levelname)-7s : %(name)s - %(message)s', level=cli.args.log_level)
    logger = logging.getLogger("ndpi_tile_cropper_parallel_cli.py")

    # Process the files in parallel
    cli.process_files_in_parallel()
