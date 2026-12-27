import os
from argparse import ArgumentParser

import git
import matplotlib.pyplot as plt
import numpy as np
from tqdm import tqdm

from pelutils.misc import git_repo_info
from pelutils.plots import Figure, get_dateticks
from pelutils.types import FloatArray, IntArray

_code_file_extensions = (
    # Python
    ".py",
    ".pyw",
    ".pyi",
    ".pyx",
    ".pxd",
    # JavaScript / TypeScript
    ".js",
    ".mjs",
    ".cjs",
    ".jsx",
    ".ts",
    ".mts",
    ".cts",
    ".tsx",
    # Web markup, styling, and templates
    ".html",
    ".htm",
    ".xhtml",
    ".css",
    ".scss",
    ".sass",
    ".less",
    ".vue",
    ".svelte",
    ".astro",
    ".ejs",
    ".hbs",
    ".mustache",
    ".pug",
    ".jinja",
    ".jinja2",
    ".j2",
    ".twig",
    ".liquid",
    ".erb",
    ".haml",
    # C / C++ / Objective-C
    ".c",
    ".h",
    ".cpp",
    ".cc",
    ".cxx",
    ".hpp",
    ".hh",
    ".hxx",
    ".inl",
    ".ipp",
    ".tpp",
    ".ino",
    ".m",
    ".mm",
    # JVM languages
    ".java",
    ".kt",
    ".kts",
    ".scala",
    ".sc",
    ".groovy",
    ".gradle",
    ".clj",
    ".cljs",
    ".cljc",
    # .NET
    ".cs",
    ".csx",
    ".vb",
    ".fs",
    ".fsi",
    ".fsx",
    ".cshtml",
    ".razor",
    ".xaml",
    ".aspx",
    # Systems languages
    ".rs",
    ".go",
    ".zig",
    ".nim",
    ".d",
    ".cr",
    ".v",
    # Apple
    ".swift",
    # Scripting languages
    ".rb",
    ".rake",
    ".php",
    ".pl",
    ".pm",
    ".t",
    ".lua",
    ".tcl",
    ".r",
    ".R",
    ".jl",
    ".dart",
    ".coffee",
    # Shell and command line
    ".sh",
    ".bash",
    ".zsh",
    ".fish",
    ".ksh",
    ".csh",
    ".ps1",
    ".psm1",
    ".psd1",
    ".bat",
    ".cmd",
    ".awk",
    ".sed",
    # Functional languages
    ".hs",
    ".lhs",
    ".ml",
    ".mli",
    ".elm",
    ".purs",
    ".ex",
    ".exs",
    ".erl",
    ".hrl",
    ".lisp",
    ".cl",
    ".el",
    ".scm",
    ".rkt",
    # Older and specialized languages
    ".f",
    ".for",
    ".f90",
    ".f95",
    ".f03",
    ".cob",
    ".cbl",
    ".pas",
    ".pp",
    ".ada",
    ".adb",
    ".ads",
    ".pro",
    ".vbs",
    ".bas",
    # Assembly and hardware description
    ".asm",
    ".s",
    ".S",
    ".sv",
    ".svh",
    ".vhd",
    ".vhdl",
    # GPU and shaders
    ".glsl",
    ".vert",
    ".frag",
    ".hlsl",
    ".wgsl",
    ".metal",
    ".cu",
    ".cuh",
    # Database
    ".sql",
    ".psql",
    ".plsql",
    ".prisma",
    # Smart contracts
    ".sol",
    ".vy",
    # Interface and schema definitions
    ".proto",
    ".thrift",
    ".graphql",
    ".gql",
    ".avsc",
    ".xsd",
    ".wsdl",
    # Build and infrastructure
    ".cmake",
    ".mk",
    ".mak",
    ".tf",
    ".tfvars",
    ".hcl",
    ".nix",
    ".bzl",
    ".dockerfile",
    # Data and configuration (often found in codebases)
    ".json",
    ".jsonc",
    ".json5",
    ".yaml",
    ".yml",
    ".toml",
    ".xml",
    ".ini",
    ".cfg",
    ".conf",
    ".properties",
    ".env",
)

_default_extensions = ", ".join(_code_file_extensions)


def _count(repo: git.Repo, branch: git.Head, exts: list[str]) -> tuple[FloatArray, dict[str, IntArray]]:
    """Count lines of all files recursively in the current working directory.

    Return an array of commit epoch times and a dict mapping file extensions to line counts
    """
    commits = list(reversed(list(repo.iter_commits())))  # List of commit from oldest to newest
    times = np.array([c.committed_date for c in commits])
    lines = {ext: np.zeros_like(times) for ext in exts}
    try:
        for i, commit in enumerate(tqdm(commits)):
            try:
                repo.git.checkout(str(commit))
            except git.GitCommandError as e:
                # This error happens if there is a file that has been moved in and out of .gitignore
                # For safety, the commit is ignored
                if "error: The following untracked working tree files would be overwritten by checkout:" in str(e):
                    continue
                raise
            for path, __ in repo.index.entries:
                try:
                    ext = next(e for e in exts if path.endswith(e) and os.path.isfile(path))  # ty: ignore[missing-union-attribute]
                except StopIteration:
                    continue
                with open(path) as f:
                    lines[ext][i] += len([line for line in f if line.strip()])
    finally:
        repo.git.checkout(branch)

    return times, lines


def _fuse_times(all_times: list[FloatArray]) -> FloatArray:
    """Merge all time arrays together into a single array that is also sorted."""
    n = sum(times.size for times in all_times)
    times = np.empty(n, dtype=int)
    idcs = [0] * len(all_times)
    for i in range(n):
        current_times = [time[idx] if idx < len(time) else float("inf") for time, idx in zip(all_times, idcs, strict=True)]
        min_time = np.argmin(current_times)
        times[i] = current_times[min_time]
        idcs[min_time] += 1
    return times


def _last_initial_zero(values: IntArray) -> int:
    if values[0] != 0:
        return 0
    return np.where(values != 0)[0][0] - 1


def linecounter(repos: list[str], output: str, extensions: str, date_format: str, no_repo_name: bool):
    file_extensions = [x.strip() for x in extensions.split(",")]
    file_extensions = [x if x.startswith(".") else "." + x for x in file_extensions]
    wd = os.getcwd()
    repo_names, all_times, all_counts = list(), list(), list()
    for possible_repo_path in repos:
        repo_path, __ = git_repo_info(possible_repo_path)
        if repo_path is None:
            raise ValueError(f"{possible_repo_path} is not a git repository")
        os.chdir(repo_path)

        repo = git.Repo()
        branch = repo.active_branch
        try:
            times, lines = _count(repo, branch, file_extensions)
        finally:
            # Reset repo
            repo.git.checkout(branch)

        repo_names.append(os.path.split(repo_path)[-1])
        all_times.append(times)
        all_counts.append(lines)
        os.chdir(wd)

    with Figure(output):
        repo_name: str | None = None
        for _i, (repo_name, times, counts) in enumerate(zip(repo_names, all_times, all_counts, strict=True)):
            for ext, line_counts in counts.items():
                if not line_counts.any():
                    continue
                non_zero = line_counts != 0
                non_zero[_last_initial_zero(line_counts)] = 1
                lab = ext + (f" ({repo_name})" if len(repo_names) > 1 and not no_repo_name else "")
                plt.plot(times[non_zero], line_counts[non_zero], marker=".", ms=8, lw=2, label=lab)

        fused_times = _fuse_times(all_times)
        plt.xticks(*get_dateticks(fused_times, date_format=date_format))
        title = "Line count over time" + (f" ({repo_name})" if len(repo_names) == 1 and not no_repo_name else "")
        plt.title(title)
        plt.xlabel("Date of commit")
        plt.ylabel("Number of non-empty lines")
        plt.legend(loc=2)
        plt.grid()


def run():
    parser = ArgumentParser()
    parser.add_argument("repos", nargs="+")
    parser.add_argument("-o", "--output", default="linecount.png", help="Path to produce output figure to.")
    parser.add_argument("-e", "--extensions", default=_default_extensions, help="Comma separated list of file extensions to look for.")
    parser.add_argument("-d", "--date-format", default="%y-%m-%d", help="How to format axis labels.")
    parser.add_argument("-n", "--no-repo-name", action="store_true", help="Disable repository name from the produced figure.")
    args = parser.parse_args()

    linecounter(args.repos, args.output, args.extensions, args.date_format, args.no_repo_name)


if __name__ == "__main__":
    run()
