# History

## 4.7.1

- Expand set of default file extensions in line counter.
- Use `ty` instead of `basedpyright` as type checker.

## 4.7.0

- Add `timezone` to `Logger.configure` for timestamps and time-based rotation.
- Include the UTC offset in log timestamps.
- Add `delete_after` to `Logger.configure` for deleting old rotated log files by total size or age.
- Allow time rotation periods with a quantity, e.g. `"7 days"` or `"12h"`.
- Fix `UniversalJsonModel` unpickling string values that look like pickled values, which could run code.
- Fix `reverse_line_iterator` for non-ASCII text and support Windows; lines now keep their line endings.
- Fix crashes in `SparseGridBlobDetection` from invalid start indices, wrap sizes, and extreme coordinates.
- Read `JobParser` config values literally without `%` interpolation.
- Require GitPython 3.1.41 or newer.

## 4.6.0

- Publish `llms.txt` and `llms-full.txt` with the documentation.
- Make `TickTock` profiling safe across threads and asyncio tasks.
- Allow `TickTock.profile` as a decorator, including on `async` functions.
- Allow `TickTock.fuse` and `TickTock.fuse_multiple` to merge different profile trees.
- Fix several `TickTock` profiling bugs.
- Make `unique` faster and multithreaded, configurable with `n_threads`.
- Add `return_groups` to `unique` for getting the indices of each unique value.
- Fix edge case bugs in `unique` and better support for edge cases and unusual arrays.
- Make `SparseGridBlobDetection` faster and use less memory.
- Add `ArgparseModel` to `job_parser` for declaring job arguments as a Pydantic model, with nested models as dotted arguments.
- Require Pydantic 2.11 or newer and Rich 13 or newer.
- Accept flag values in config files regardless of case.
- Raise `ConfigError` for config keys without a value on non-flag arguments and for `name` keys.
- Fix arguments named `config` when using config files, and reject arguments named `explicit-args` or `docfile-content`.
- Fix `git_repo_info` failing in repositories without commits, for which the commit is now `None`, and return `(None, None)` for bare repositories.
- Add `misc.pformat` for pretty-formatting Pydantic models and other objects.

## 4.5.0

- Escape literal Rich markup in logged text and align table columns containing wide Unicode characters.
- Add `Table.to_markdown` for exporting tables as Markdown pipe tables.
- Render `Table.to_latex` directly from table data so cell contents cannot be mistaken for table formatting.
- Move project metadata and dependencies to `pyproject.toml`; build distributions with uv.
- Clarify `TickTock` reset behavior while active.
- Allow passing Pydantic serialization and validation options to `UniversalJsonModel` JSON-dictionary methods.
- Add `AGENTS.md` and skills.

## 4.4.0

- Add `TickTock.as_active` context manager and corresponding `get_active_ticktock`.

## 4.3.1

- Improve `serialization` documentation.
- Improve `stats` documentation.
- Make `SparseGridBlobDetection` uncopiable and unpickleable.

## 4.3.0

- Added legacy module for exposing old functionality which is very hard to upgrade.

## 4.2.1

- Expose `SparseGridBlobDetection.done` and improve behaviour on empty grids.
- Provide wheels ARM builds for Windows.
- Provide (experimental) wheels for Python 3.15.
- Provide wheels for free-threaded Python.

## 4.2.0

- Clarify behaviour of `nargs` in `RequiredArg` and `OptionalArg`, and remove inappropriate assert.
- Added read-only state properties to `SparseGridBlobDetection` for inspecting blob detection progress.
- Added automatic start index selection to `SparseGridBlobDetection.find_single_blob`.

## 4.1.0

- Added `TickTock.profile_loop` for profiling work performed for each loop element.
- Added `TickTock.profile_next` for profiling iterator element retrieval.
- Added `__repr__` method to `Logger` and `Table`.
- Made path resolution in `Logger` more robust.

## 4.0.0 - Breaking changes

Version 4 of `pelutils` is largely a cleanup update.
`pelutils` has accumulated a lot of tech debt over the years, resulting in much functionality being inappropriately named, having bad ergonomics, or already being covered in widely used libraries.
A very large amount of functionality is also exported top-level, without any consideration of unintended reexports.

Version 4 intends to clean this up.
Naturally, this has required massive breaking changes to achieve, so updating existing code bases to use version 4 will take some work.
However, the result is a less bloated and more user-friendly library.
Documentation has also been massively improved and is exposed on the brand new [documentation website](https://pelutils.readthedocs.io).

### Additions

- Added documentation at [pelutils.readthedocs.io](https://pelutils.readthedocs.io).
- Added explicit public exports to public modules.
- Added `SparseGridBlobDetection` which implements lightning-fast blob detection in sparse grids.

### Changes

- Minimum supported Python version is now 3.11.
- Curated the top-level `pelutils` API.
  All functionality now has to be imported from relevant submodules rather than as top-level imports.
- Replaced `rapidjson` dependency with built-in `json`.
- Renamed `DataStorage2` to `UniversalJsonModel` and moved it from `pelutils.datastorage2` to `pelutils.serialization`.
- Renamed `model_safe_dump` and `model_safe_load` to `to_json_dict` and `from_json_dict`.
- `UniversalJsonModel.save` and `.load` now accept a full file path instead of a directory and optional filename.
- Renamed parser `abbrv`, `todict`, `reserved_abbrvs`, and `encoding_seperator` to `abbrev`, `to_dict`, `reserved_abbreviations`, and `encoding_separator`.
- Renamed `Parser`, `Argument`, and `Option` to `JobParser`, `RequiredArg`, and `OptionalArg`.
- Renamed logger `default_seperator` to `default_separator` and TickTock timer `id` parameters to `key`.
- Renamed and simplified `tensor_bytes` to `array_bytes`.
- Renamed `Table.tex` -> `Table.to_latex`.
- Renamed `HardwareInfo` to `hardware_info` and made it lazy and more convenient.
  Also moved along with `OS` to new `_misc.platform` submodule.
- Renamed `z` -> `z_score`.
- Use `\n` as default line separator instead of `os.linesep`.
- Profiling with `TickTock` can now only be done with context blocks, removing a common bug nest.
  Made `TickTock.end_profile` has been made private, the context management has received a severely needed cleanup.
- `TickTock.fuse_multiple` now accepts a sequence rather than using argument unpacking.
  It can also handl empty sequences.
- ARM wheels are now build natively on ARM instead of on emulator.
- `unique` still accepts `ArrayLike` but always returns numpy arrays.

### Removals

- Removed deprecated `DataStorage`; use `UniversalJsonModel` instead.
- Removed deprecated `set_seeds`, `raises`, and `thousands_seperators` helpers.
- Removed deprecated `Profile.hits`, `TickTock.stringify_time`, `TickTock.measurements_by_profile_name`, and `TickTock.__len__`.
- Removed moving average functions from `pelutils.ds.plots`.
  These are reasonably well covered by [`scipy.ndimage`](https://docs.scipy.org/doc/scipy/reference/ndimage.html).
- Removed mandatory `location` argument from `JobParser`.
- Removed `get_timestamp` and `get_timestamp_for_files` functions.
- Removed `binary_search` as it is already well-covered by the built-in `bisect` module.
- Removed `split_path` which is covered by `Path.parents`.
- Removed `corr_ci`.
- Removed `SimplePool` as the issue it solved is [not an issue](https://github.com/pytest-dev/pytest-cov/issues/250) in newer pytest versions.
- Removed niche and unintuitive features from `TickTock`.
- Removed `Logger.test_bool_input`.

### Fixes

- Fixed bug in `Table` where invalid list lengths could be added before being detected.
- `hardware_info.cpu` no longer raises an unintended KeyError on ARM and instead returns `"Unknown"`.
- Nested limits with `Logger.level` and `Logger.no_log` now works correctly.

## 3.9.0

- Make `unique` importable directly importable from `pelutils`.
- Make `unique` support `pandas.Series` objects.
- Make `unique` support zero-size arrays.
- Officially support numpy arrays of string and bytes in `unique`.
- Better error handling in `unique`.
- Fix bug where importing `pelutils.ds` without having torch installed would cause an import error.
- Add `BytesArray`, `ObjectArray`, and `StringArray` to `pelutils.types`.

## 3.8.5

- Add `BoolArray` and `ComplexArray` numpy array types.
- Fix bug where views of `torch` tensors got pickled in full with `DataStorage2.model_safe_dump`, not just the view.

## 3.8.4

- Add `DataStorage2.model_safe_dump` and `DataStorage2.model_safe_load`.

## 3.8.3

- `DataStorage2.save(...)` now automatically creates subfolders as needed.

## 3.8.2

- Serialise more types to human-readable strings with `DataStorage2`.
- Correct type hints in `Logger`.

## 3.8.1

- Update README with better examples.
- Do not include unit tests in distribution.
- Add `py.typed`.

## 3.8.0

- Deprecated `DataStorage`.
- Added the much superior `DataStorage2`.
- Added `pretty_json`.

## 3.7.0

- Made linting and formatting significantly stricter.
- Made code checked by `basedpyright`.
- Improved type hints.
- Exposed `Logger.is_configured`.
- Removed examples which were largely lackluster and not up-to-date.
- Added `types` submodule for convenient data type definitions.
- Deprecated `set_seeds` and `raises`.

## 3.6.2

- Correct type hints in `unique`.

## 3.6.1 - No library changes

- Added classifiers to `setup.py`

## 3.6.0 - Minor breaking change

- Added `reset_profiles` method to `TickTock`.
- Added `do_at_interval` for triggering events at intervals.
- Added `disable` option to `TickTock.profile`.
- Updated libraries for running tests and distribution wheels.
This has no direct impact but it has forced the rename `UnitTestCollection.test_path` -> `UnitTestCollection.get_test_path` to prevent `pytest` complaining.
- Wheels are no longer provided for x86 MAC but are for Apple Silicon.
- Wheels are now actually provided again (whoops).

## 3.5.0

- Added support and pre-built wheels for Python 3.13.
- Added more default extensions to `linecounter`.
- Allowed default value of `None` for list argument in `Parser`.
- Accept floats for degrees of freedom in chi-squared distribution.
- Printing a `TickTock instance` now uses suitable instead of hardcoded units.
- Deprecated `TickTock.stringify_time`.
- Removed `TimeUnits.minute`.
- Improved `write_documentation` function, including append option.

## 3.4.1

- Fixed bug where `linecounter` could not be properly run from command line.

## 3.4.0

- Made `UnitTestCollection` use `tempfile` for better management of temporary directories.
- Improved type hinting in some places.
- Improved and expanded documentation.
- Cleaned up `linecounter` and removed `click` as a dependency.
- Made the whole library linter compliant and thus code style more uniform.

## 3.3.0

- Began stricter adherence
- Improved error message for unparsable type in config files

## 3.2.0

- Deprecated `TickTock.__len__`
- Deprecated `thousands_separators` due to better built-in syntax
- Added support for `pathlib.Path` instead of solely using string paths
- Added `torch` support to `unique` function
- Added rotation support to logger
- Fixed keyboard interrupts not killing profiles

## 3.1.0

- Removed final newline from Logger.log_repo and added option to set level
- Deprecated `Profile.hits` to instead only save aggregated statistics to prevent potential memory issues
- Deprecated `TickTock.measurements_by_profile_name` in favour of `TickTock.stats_by_profile_name`

## 3.0.1

- Add ruff linting
- Fixed hashing of TickTock profiles, removing the chance of potential hash collisions
- Added `TickTock.measurements_by_profile_name` which exposes measurements from a given profile

## 3.0.0 - Breaking changes

- Minimum Python version is now 3.9
- Strip all logged lines of extra whitespace
- Align logged lines with four space indents
- Do not automatically create subplots figure and axis in Figure
- Changed default axis timestamp labels to be more readable
- Support lists in moving average functions
- Changed DataStorage to have default name based on class name
- Non json-serializable data in DataStorage instances are now saved to a single pickle file
- Prevent NameError being raised if an exception was raised inside nested profiling without the use of `with TT.profile`
- Added `string` method to `HardwareInfo` for easy formatting
- Removed `no_grad` decorator, as this was already implemented in PyTorch
- Updated `JobDescription` to only include relevant and nonprivate attributes
- Renamed development distribution from `tests` to `dev`
- Added `tensor_bytesize` function to get the size of NumPy arrays and PyTorch tensors in bytes
- Added optional ID to `TickTock.tick` and `TickTock.tock` methods for multiple concurrent timings
- Added option to print the stacktrace with `log.log_with_stacktrace`
- Allowed setting `--name` with `Parser` even when `multiple_jobs` is `True`
- Exposed method for writing or appending configuration file to existing job folder
- Removed `[ds]` submodule as an install option -- PyTorch now has to be installed separately if the relevant features are needed
- `HardwareInfo` now supports multiple GPUs
- Removed `click` as a dependency
- Improved default table entry alignment
- Improved default `Figure` parameters
- Added option to set label size in `Figure`
- `name` no longer reserves `-n` abbreviation
- Renamed `c_ptr` to the more sensible `array_ptr`
- Changed parser submodule default values and error handling
- Added option to only parse a subset of sections in a config file
- Removed standard deviation calculation from profiles, as it was kind of pointless

### Bug fixes

- Fixed missing `__init__.py` in `_entry_points` module
- Fixed incorrect whitespace when printing multiline logs
- Fixed wrong type annotation in `log.configure`
- Fixed wrong return type in `exp_moving_avg`
- Appending now works with `jsonl`
- Fixed wrong type annotation in `Figure`'s `figsize` argument
- `array_ptr` (formerly `c_ptr`) now works for CUDA tensors
- Fixed `Parser` allowing `Argument` without given values when not using a config file

## 2.0.0 - Breaking changes

- Added `reset` method to `TickTock`
- Removed `TickTock.remove_outliers`
- Moved `is_windows` to static `OS` attribute, which also contains `is_mac` and `is_linux`
- Added `HardwareInfo`, which contains a bunch of system hardware information
- `Figure` now automatically creates necessary subdirectories
- Added `add_external_measurements` method to `TickTock`
- Added `tex` method to `Table` for producing LaTeX code for a `tabular` environment
- Replaced `clear_folders` argument in `Parser.parse_args` method with `JobDescription.prepare_directory` method
- `Parser` documentation files are now put in individual job directories when using `JobDescription.prepare_directory`
- `Parser.document` has been removed
- Changed from BSD-3-Clause license to MIT license

### Bug fixes

- Fixed different profiles with the same name in `TickTock` causing incorrect behavior
- Fixed `Parser` being unable to read cased arguments from config files

## 1.1.0

- Include `hashmap.c` license in distributions
- Include all header files in source distributions
- Fix `log.log_errors` logging `SystemExit(0)` as raised by `click` upon successful execution
- Moved away from NumPy API for easier install
- Added `get_timestamp_for_files`
- Fixed various parser bugs

## 1.0.0 - Breaking changes, first stable release

- Removed `log.tqdm`
- Added binning functions to `pelutils.ds.plot`
- Added `pelutils.ds.distributions` with `scipy` distributions that use same notation as Jim Pitman's "Probability"
- Added `examples` directory, which currently only has plotting examples
- Removed `subfolder` attribute on `DataStorage` as this was cause for much confusion and many issues
- Changed pickle extension from `p` to `pkl`
- Added option to clear existing data folder saving with `DataStorage`
- Added indent option to `json` files saved by `DataStorage`
- Made naming of different submodules consistent
- Added `linecounter` entry point that allows plotting development of code in repositories over time
- Made `get_repo` return the absolute repository path
- Made logger use absolute instead of relative paths preventing issues with changing working directory
- Renamed `vline` to `hline` in `Table` as the line was horizontal rather than vertical
- Added `jsonl.dumps` and `jsonl.loads` and made all functions in `jsonl` module use same naming scheme as `json`
- Added support for Pytorch tensors to `c_ptr`
- Added `log.no_log` for disabling logging
- Renamed `Levels` to `LogLevels` as that makes it clearer in usage context
- `unique` can now take non-contiguous arrays and also has an `axis` argument
- Added a command line entry to examples, `pelexamples`
- Added a `binary_search` for searching in ordered iterables in `log(n)` time
- Added moving average function and variations thereof for plotting noisy data with uneven spacing
- Made `TickTock.tick` void and `TickTock.tock` raise `TickTockException` if `.tick` not called first
- Changed to `rapidjson` instead for built-in `json` module for all json operations for strictness and that sweet performance
- Added `reverse_line_iterator` for iterating through a file backwards
- Renamed `throws` to `raises`
- Reanedm `thousand_seps` to `thousands_seperators`
- Renamed HISTORY.md to CHANGELOG.md
- Made `get_timestamp` arguments keyword-only
- Added `restore_argv` decorator that allows safe testing of simulated `sys.argv`
- Added `except_keys` function for removing a list of keys from a dictionary
- Renamed `thousand_seps` to `thousands_seperators`
- Made C functions to work on most platforms
- Added `is_windows` function
- Removed `TickTock.profile_iter`
- Added `SimplePool` for testing with `multiprocessing.Pool`
- Renamed `MainTest` to `UnitTestCollection`
- Removed `BatchFeedForward`
- Added `Figure` plotting context class for easier plotting settings control
- Added convenience function for adding dates on the x axis, `get_dateticks`
- Added convenience function for getting path in test context, `UnitTestCollection.test_path`

### Bug fixes

- Fixed a bug where a backslash would sometimes be printed from the logger before square brackets
- Fixed `raises` throwing errors if error was not caught
- Made `thousands_seperators` work with negative numbers
- Made `corr_ci` handle all iterable types correctly

## 0.6.9 - Nice

- Made `load_jsonl` load the file lazily

## 0.6.7

- Logger can now be used without writing to file

## 0.6.6

- Fixed parser naming when using config files and not `multiple_jobs`
- Fixed parser naming when using cli only and `multiple_jobs`

## 0.6.5 - Breaking changes

- `Parser.parse` now returns only a single experiment dict if `multiple_jobs` is False
- Improved logger error messages
- Added `Parser.is_explicit` to check if an argument was given explicitly, either from CLI or a config file
- Fixed bug in parser, where if a type was not given, values from config files would not be used
- Made fields that should not be used externally private in parser
- Made `pelutils.ds.unique` slightly faster

## 0.6.4 - Breaking changes

- Commit is now logged as `DEBUG`
- Removed `BatchFeedForward.update_net`
- `BatchFeedForward` no longer requires batch size and increase factor as an argument
- Removed `reset_cuda` function, as was a too small and obscure function and broke distributed training
- Added `ignore_missing` field to `DataStorage` for ignoring missing fields in stored data

## 0.6.3 - Breaking changes

- Fixed bug where TickTock profiles would sometimes not be printed in the correct order
- Removed `TickTock.reset`
- Added `__len__` and `__iter__` methods to `TickTock`
- Added option to print standard deviation for profiles
- Renamed `TimeUnit` to `TimeUnits` to follow `enum` naming scheme
- Time unit lengths are now given in units/s rather than s/unit

## 0.6.2

- `TickTock.__str__` now raises a `ValueError` if profiling is still ongoing to prevent incorrect calculations
- Printing a `TickTock` instance now indents percentage of time spent to indicate task subsets

## 0.6.1

- Added `subfolder` argument to `Parser.document_settings`

## 0.6.0 - Breaking changes

- A global instance of `TickTock`, `TT`, has been added - similar to `log`
- Added `TickTock.profile_iter` for performing profiling over a for loop
- Fixed wrong error being thrown when keyboard interrupting within `with TT.profile(...)`
- All collected logs are now logged upon an exception being thrown when using `log.log_errors` and `collect_logs`
- Made `log.log_errors` capable of handling chained exeptions
- Made `log.throw` private, as it had little use and could be exploited
- `get_repo` no longer throws an error if a repository has not been found
- Added utility functions for reading and writing `.jsonl` files
- Fixed incorrect `torch` installations breaking importing `pelutils`

## 0.5.9

- Add `split_path` function which splits a path into components
- Fix bug in `MainTest` where test files where not deleted

## 0.5.7

- Logger prints to `stderr` instead of `stdout` at level WARNING or above
- Added `log.tqdm` that disables printing while looping over a `tqdm` object
- Fixed `from __future__ import annotations` breaking `DataStorage`

## 0.5.6

- DataStorage can save all picklable formats + `torch.Tensor` specifically

## 0.5.5

- Test logging now uses `Levels.DEBUG` by default
- Added `TickTock.fuse_multiple` for combining several `TickTock` instances
- Fixed bugs when using multiple `TickTock` instances
- Allow multiple hits in single profile
- Now possible to profile using `with` statement
- Added method to logger to parse boolean user input
- Added method to `Table` for adding vertical lines manually

## 0.5.4 - Breaking changes

- Change log error colour
- Replace default log level with print level that defaults to `Levels.INFO`

  `__call__` now always defaults to `Levels.INFO`
- Print microseconds as `us` instead of `mus`

## 0.5.3

- Fixed missing regex requirement

## 0.5.2

- Allowed disabling printing by default in logger

## 0.5.1

- Fixed accidental rich formatting in logger
- Fixed logger crashing when not configured

## 0.5.0 - Breaking changes

- Added np.unique-style unique function to `ds` that runs in linear time but does not sort
- Replaced verbose/non-verbose logging with logging levels similar to built-in `logging` module
- Added `with_print` option to `log.__call__`
- Undid change from 0.3.4 such that `None` is now logged again
- Added `format` module. Currently supports tables
- Updated stringification of profiles to include percentage of parent profile
- Added `throws` function that checks if a functions throws an exception of a specific type
- Use `Rich` for printing to console when logging

## 0.4.1

- Added append mode to logger to append to old log files instead of overwriting

## 0.4.0

- Added `ds` submodule for data science and machine learning utilities

  This includes `PyTorch` utility functions, statistics, and `matplotlib` default values

## 0.3.4

- Logger now raises errors normally instead of using `throw` method

## 0.3.3

- `get_repo` now accepts a custom path search for repo as opposed to always using working dir

## 0.3.2

- `log.input` now also accepts iterables as input

  For such inputs, it will return a generator of user inputs

## 0.3.1 - Breaking changes

- Added functionality to logger for logging repository commit
- Removed function `get_commit`
- Added function `get_repo` which returns repository path and commit

  It attempts to find a repository by searching from working directory and upwards
- Updates to examples in `README` and other minor documentation changes
- `set_seeds` no longer returns seed, as this is already given as input to the function

## 0.3.0 - Breaking changes

- Only works for Python 3.7+

- If logger has not been configured, it now does no logging instead of crashing

  This prevents dependecies that use the logger to crash the program if it is not used
- `log.throw` now also logs the actual error rather than just the stack trace
- `log` now has public property `is_verbose`
- Fixed `with log.log_errors` always throwing errors
- Added code samples to `README`
- `Parser` no longer automatically determines if experiments should be placed in subfolders

  Instead, this is given explicitly as an argument to `__init__`

  It also supports boolean flags in the config file

## 0.2.13

- Readd clean method to logger

## 0.2.12 - Breaking changes

- The logger is now solely a global variable

  Different loggers are handled internally in the global _Logger instance

## 0.2.11

- Add catch property to logger to allow automatically logging errors with with
- All code is now indented using spaces

## 0.2.10

- Allow finer verbosity control in logger
- Allow multiple log commands to be collected and logged at the same time
- Add decorator for aforementioned feature
- Change thousand_seps from TickTock method to stand-alone function in `__init__`
- Verbose logging now has same signature as normal logging

## 0.2.8

- Add code to execute code with specific environment variables

## 0.2.7

- Fix error where the full stacktrace was not printed by log.throw
- `set_seeds` now checks if torch is available

  This means torch seeds are still set without needing it as a dependency

## 0.2.6 - Breaking changes

- Make Unverbose class private and update documentation
- Update formatting when using .input

## 0.2.5

- Add input method to logger

## 0.2.4

- Better logging of errors

## 0.2.1 - Breaking changes

- Removed torch as dependency

## 0.2.0 - Breaking changes

- Logger is now a global variable, `log`

  Logging should happen by importing the log variable and calling `.configure` to set it up

  To reset the logger, `.clean` can be called
- It is still possible to just import `Logger` and use it in the traditional way, though `.configure` should be called first
- Changed timestamp function to give a cleaner output
- `get_commit` now returns `None` if `gitpython` is not installed

## 0.1.2

- Update documentation for logger and ticktock
- Fix bug where seperator was not an argument to `Logger.__call__`

## 0.1.0

- Include `DataStorage`
- Logger can throw errors and handle seperators
- TickTock includes time handling and units
- Minor parser path changes

## 0.0.1

- Logger, Parser, and TickTock added from previous projects
