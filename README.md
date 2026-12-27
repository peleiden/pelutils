# pelutils

[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![ty](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ty/main/assets/badge/v0.json)](https://github.com/astral-sh/ty)
[![checks](https://github.com/peleiden/pelutils/actions/workflows/checks.yml/badge.svg?branch=master)](https://github.com/peleiden/pelutils/actions/workflows/checks.yml)
[![Coverage Status](https://coveralls.io/repos/github/peleiden/pelutils/badge.svg?branch=master)](https://coveralls.io/github/peleiden/pelutils?branch=master)
[![PyPi](https://img.shields.io/pypi/v/pelutils.svg)](https://pypi.org/project/pelutils/)
[![Python versions](https://img.shields.io/pypi/pyversions/pelutils)](https://img.shields.io/pypi/pyversions/pelutils)
[![image](https://img.shields.io/pypi/l/pelutils.svg)](https://github.com/peleiden/pelutils/blob/master/LICENSE.txt)
[![readthedocs](https://app.readthedocs.org/projects/pelutils/badge/?version=latest)](https://pelutils.readthedocs.io/en/latest/)

**The Swiss army knife of Python projects**

Every project, experiment, or one-off script inevitably ends up reinventing much of
the same plumbing: some way to time a loop, saving and loading data to and from disk
in a convenient and human-readable manner, a decent logger, parsing a config file, a readable table.
`pelutils` bundles the good versions of these so you can get straight to the actual
work. It has no required dependencies beyond the scientific-Python staples, ships
type hints (including `py.typed`), and is easy to start using.

📖 **Full documentation: [pelutils.readthedocs.io](https://pelutils.readthedocs.io)**

## Highlights

- **Logger** — easy-to-use, colourful console output, log files with rotation, automatic
  stacktrace capture, and safe logging from multiple processes.
- **Timer & profiler** — a Matlab-style `tick`/`tock` timer and a near-zero-overhead
  profiler that prints a readable breakdown of where your time goes.
- **`UniversalJsonModel`** — a `pydantic.BaseModel` that can save *any* attribute to a
  human-readable JSON file (numpy arrays, tensors, and other unserialisable types are
  pickled transparently) and load it straight back.
- **`ArgparseModel`** — write a Pydantic model, get a typed, validated CLI with config
  file support, multi-job configs, and nested argument groups. No argparse boilerplate.
- **`unique`** — a linear-time drop-in for `numpy.unique`, dramatically faster on
  large arrays (backed by a small C extension).
- **Data-science helpers** — a `matplotlib` `Figure` context manager with improved default
  settings over `matplotlib`, histogram binning, reparametrised scipy distributions,
  `z_score`, LaTeX-ready tables, and numpy type aliases.

## Installation

```sh
pip install pelutils
```

`pelutils` supports Python 3.11+. A small subset of functionality can additionally
make use of [`PyTorch`](https://pytorch.org), which must be installed separately.

> **Importing:** every feature lives in its own submodule and must be imported from
> there — e.g. `from pelutils.logging import log`. Only `__version__` is exported at
> the top level. See the [docs](https://pelutils.readthedocs.io) for the full API.

## Coding agents

The documentation is published in a form suited for coding agents:
[`llms.txt`](https://pelutils.readthedocs.io/en/stable/llms.txt) is a short index of what
`pelutils` offers, and [`llms-full.txt`](https://pelutils.readthedocs.io/en/stable/llms-full.txt)
contains the usage guide and public API in one file. To make sure agents working
in your project reach for `pelutils` instead of rewriting its functionality, add something
like this to your `AGENTS.md` or `CLAUDE.md`:

```md
This project uses `pelutils` (logging, timing and profiling, JSON serialization, config
parsing, fast `unique`, plotting, stats, tables). Before writing a utility, check
https://pelutils.readthedocs.io/en/stable/llms.txt to see if it already exists.
```

## Logging

Python's built-in `logging` is powerful but fiddly to set up, and a bare `print` gives
you no importance levels, no timestamps, and nothing on disk to look at afterwards. This logger hits
the sweet spot: one `configure` call and you get colour-coded, timestamped output to both
the console and a log file, with severity levels, log rotation, one-line exception logging,
and multiprocessing-safe collection.

```py
from datetime import UTC

from pelutils.logging import log, LogLevels

# Set up the logger by giving it the file to write to
# Omit the path to only print, never write a file
log.configure("train.log")

# If an exeption occurs anywhere in the code inside `log.log_errors`, it is logged with its full, chained stacktrace, then re-raised
with log.log_errors:
    log.section("Training run")  # Highlighted section header
    log(f"Loaded {len(dataset):,} samples")  # Logs at INFO level
    for epoch in range(epochs):
        loss = train_one_epoch()
        log.debug(f"Epoch {epoch}: loss {loss:.4f}")  # Logs at DEBUG level - by default, only saved to the log file, but not printed to the console
        if loss > 1e3:
            log.warning("Loss is diverging")  # Logs at WARNING level
    log.debug("Final weights", model.state_dict().keys())

    save_checkpoint(model)

# Temporarily change or silence the log level
with log.level(LogLevels.ERROR):
    log.warning("Suppressed")

# Rotate the log file by time or size
log.configure("train.log", rotation="day")    # or "1 GB", "7 days", "12h", ...
# Delete old log files beyond a total size or age
log.configure("train.log", rotation="day", delete_after="30 days")  # or "10 GB", ...

# Use a specific timezone for timestamps and rotation instead of local time
log.configure("train.log", timezone=UTC)
```

When using multiprocessing, wrap a worker in `with log.collect():` so its lines are
written together instead of interleaving with other processes. See the
[logging docs](https://pelutils.readthedocs.io/en/latest/api/pelutils.logging.html) for input helpers, multiple loggers,
and more.

## Timing and profiling

When you want to know where a script spends its time, `cProfile` gives you a wall of
function-level numbers, and manual `time.perf_counter()` calls quickly turn into
bookkeeping. `TickTock` sits in between: wrap the sections *you* care about in named,
nestable context managers and print a readable table of totals, hit counts, averages,
and each section's share of its parent's time. The per-profile overhead is tiny, so it
happily lives inside hot loops and long-running jobs.

```py
from pelutils.ticktock import TT

# Time a single block, Matlab style
TT.tick()
model = train_model(data)
print(f"Training took {TT.tock():.1f} s")

# Profile named sections across a loop, nesting them however you like
for image in images:
    with TT.profile("Process image"):
        with TT.profile("Load"):
            img = load(image)
        with TT.profile("Resize"):
            img = resize(img, (224, 224))
        with TT.profile("Inference"):
            predict(model, img)

# Profile loop-body work element by element without manual context managers
for image in TT.profile_loop("Process image", images):
    process(image)

# Or profile the time spent fetching elements from a lazy iterator
for batch in TT.profile_next("Load batch", iter(dataloader)):
    train_on(batch)

# Print a table of hits, total time, and average time for each section
print(TT)
```

`with TT.profile("name", hits=n):` records `n` hits at once, which is handy for very
tight loops or for a block that processes `n` items in parallel. `TT.do_at_interval(...)`
turns the same instance into a throttle for periodic tasks. The default `TT` is a
shared instance that is safe to profile with from multiple threads and asyncio tasks;
construct your own with `TickTock()` when you need isolation.

## Serialisation

`UniversalJsonModel` is for storing Pydantic models that contain a mixture of ordinary JSON
values and Python-specific values. Ordinary values remain JSON, so the file structure can be
inspected and diffed. Values that JSON cannot represent, such as NumPy arrays, tensors, and
other Python objects, are stored as base64-encoded pickle payloads.

The `save()` and `load()` methods support convient file-based workflows.
`save()` serialises the model to a JSON file, while `load()` reconstructs the model from one.
Use `to_json_dict()` and `from_json_dict(...)` when the serialized representation belongs inside
another structure or is handled by another storage layer.

```py
import numpy as np
from pydantic import BaseModel
from pelutils.serialization import UniversalJsonModel
from pelutils.types import FloatArray

class Nested(BaseModel):
    label: str

class Result(UniversalJsonModel):
    accuracy: float
    predictions: FloatArray   # numpy arrays are handled automatically
    meta: Nested

result = Result(
    accuracy=0.97,
    predictions=np.arange(5, dtype=np.float16),
    meta=Nested(label="run-1"),
)

result.save("results/run-1.json")
result = Result.load("results/run-1.json")
```

`pretty_json` is a string-returning formatter for standalone dictionaries and lists. It fills the
same role as `json.dumps`, with compact nested containers and wrapped primitive lists; write the
returned string to a file when needed. The module also includes JSONL read/write helpers
(`jsonl_dump`, `jsonl_load`, ...) for newline-delimited records.

This format is intended for trusted configuration objects, application state, experiment results, etc., not as a
language-neutral interchange format. Pickle payloads are Python-specific and loading them can
execute arbitrary code. Do not load files from untrusted sources.

## Config and command-line argument parsing

Your config is a Pydantic model. `ArgparseModel` turns it into a CLI: fields become
`--kebab-case` options, help text comes from `Field(description=...)` and the
docstring, and every value is validated by Pydantic. What you get back is an instance
of your class, so your editor and type checker know every field.

```py
from pathlib import Path
from pydantic import BaseModel, Field
from pelutils.job_parser import ArgparseModel

class Optimizer(BaseModel):
    learning_rate: float = Field(1e-4, gt=0, description="Optimizer learning rate")
    momentum: float = 0.9

class TrainConfig(ArgparseModel):
    """Train a model."""

    data_path: Path = Field(description="Training data directory")  # No default: required
    fp16: bool = False                                              # False default: a flag
    layers: list[int] = [64, 64]                                    # Takes any number of values
    optimizer: Optimizer = Optimizer()                              # --optimizer.learning-rate etc.

# cfg is a fully typed and validated Pydantic model
cfg = TrainConfig.parse_job()
```

```sh
python train.py --help
python train.py --data-path data --fp16 --layers 128 128 --optimizer.learning-rate 3e-4
```

Config files come for free. The command line overrides the config file, which overrides
field defaults. One INI file can hold several named jobs sharing a `[DEFAULT]` section:

```ini
[DEFAULT]
data-path = data
fp16

[small]
layers = 32 32

[large]
layers = 512 512 512
optimizer.learning-rate = 3e-5
```

```py
for job in TrainJob.parse_jobs():
    job.write_documentation(Path("runs") / job.name / "arguments.ini")  # Reproducible runs
    ...
```

```console
python train.py --config-file config.ini --optimizer.momentum 0.95  # Override applies to all jobs
python train.py --config-file config.ini:large                      # Run just one
```

Add `UniversalJsonModel` as a base to save and load jobs as JSON, and use
`Field(init=False)` for fields that should not be arguments. See the
[`ArgparseModel` docs](https://pelutils.readthedocs.io/en/latest/api/pelutils.job_parser.html)
for the full mapping from types to arguments.

Need to build the arguments dynamically? `JobParser` is the untyped core underneath,
taking `RequiredArg`, `OptionalArg`, and `Flag` objects and returning jobs with the
same config and override behaviour.

## Fast `unique`

A linear-time alternative to `numpy.unique`, significantly faster on large arrays. Unlike with `np.unique`, the returned elements are unsorted.

```py
import numpy as np
from pelutils.array import unique

x = np.random.randint(0, 100, size=10_000_000)
values = unique(x)
values, index, inverse, counts = unique(
    x, return_index=True, return_inverse=True, return_counts=True,
)
values, groups = unique([1, 2, 3, 1], return_groups=True)  # groups[0] is array([0, 3])
```

Large arrays use multiple threads, limited by the `n_threads` argument, or else the available CPUs up to 8.

## Data science

### Statistics

Common statistical helpers, plus wrappers around SciPy distributions reparametrised
as in Jim Pitman's *Probability* (rather than SciPy's `loc`/`scale`, which are
unintuitive for many distributions).

```py
from pelutils.stats import expon
from pelutils.stats import z_score

# 95 % confidence interval half-width for a standard normal
half_width = z_score()  # standard deviation is 1

# Upper 1 % critical value for an Exponential(lambda=2)
zval = z_score(alpha=0.01, two_sided=False, distribution=expon(lambda_=2))
```

### Plotting

The `Figure` context manager fixes common `matplotlib` annoyances — sensible default
figure and font sizes, easy styling — and saves and closes the figure for you while
restoring `rcParams` afterwards.

```py
import matplotlib.pyplot as plt
from pelutils.plots import Figure, histogram, normal_binning

with Figure("plot.png", figsize=(20, 10), fontsize=20):
    plt.scatter(x, y, label="Data")
    plt.grid()
    plt.title("Very nice plot")
# Saved to plot.png and closed here

# histogram returns x and y coordinates ready for unpacking
plt.plot(*histogram(data, binning_fn=normal_binning))
```

Three binning functions are provided — `linear_binning`, `log_binning`, and
`normal_binning` (more resolution near the centre of roughly-normal data) — and custom
binning functions are supported. See the
[plotting docs](https://pelutils.readthedocs.io/en/latest/api/pelutils.plots.html).

### Numpy type aliases

Type aliases so you (and your type checker) do not have to track array dtypes by hand.

```py
from pelutils.types import FloatArray, IntArray, BoolArray

def process(features: FloatArray, labels: IntArray, mask: BoolArray): ...
```

## Also included

- `pelutils.misc.Table` — build aligned text tables which can be exported to LaTeX with `Table.to_latex()` or Markdown with `Table.to_markdown()`.
- `pelutils.misc.hardware_info` / `OS` — describe the machine the code runs on.
- `pelutils.misc.git_repo_info` — the repo and commit the code is executing in.
- Assorted file and dict helpers (`reverse_line_iterator`, `except_keys`, ...).
- `pelutils.tests` — pytest helpers: a `UnitTestCollection` base class with a managed temp directory, and a `restore_argv` decorator.

## Supported platforms

Precompiled wheels are provided for most common platforms.
If no wheel matches, `pip` builds from source which requires `<Python.h>` — install it with
`sudo apt install python3-dev` (Ubuntu) or `sudo dnf install python3-devel` (Fedora).

32-bit systems are not fully supported.
Most of the library is Python-only and should work but using any C-dependent code (namely `unique` and `SparseGridBlobDetection`) is likely to end in a segfault.

## Development

Use [uv](https://docs.astral.sh/uv/) for dependency management, builds, and running
development tools. Install uv, then from the repository root sync the development
environment (a C compiler and Python headers are required to build the native extension):

```sh
uv sync --python 3.11 --group dev
```

The `dev` dependency group includes CPU-only PyTorch and documentation tools.

Run checks and tools through `uv run`:

```sh
# Linting and formatting
uv run --python 3.11 ruff format pelutils tests
uv run --python 3.11 ruff check pelutils tests
# Type checking
uv run --python 3.11 ty check pelutils
# Unit tests
uv run --python 3.11 pytest tests --cov pelutils
# Build docs
uv run --python 3.11 make -C docs html
# Preview at docs/build/html/index.html
```

After changing C sources, rebuild the extension with
`uv sync --python 3.11 --group dev --reinstall-package pelutils`.

The wheel-build CI tests each built wheel in a cibuildwheel environment provisioned
from the locked `dev` group with uv; pytest runs against the installed wheel. Read the
Docs also syncs that group through uv.

## Updating and releasing

`pelutils` uses the `master` branch as a stable development branch.
The `release` branch contains the latest version on PyPI.
New features should be made in feature branches from `master` that can be merged into `master` once ready.
When a new release is ready, update `pyproject.toml` and rebase `master` onto `release`.
Then push a new tag from `release` named `vX.Y.Z`.

When new code is merged into `master`, the checks listed above are run.
To build distribution artifacts locally, use `uv build --python 3.11`.
