from __future__ import annotations

import operator
from typing import SupportsIndex

import _pelutils_c as _c  # ty: ignore[import-not-found]
import numpy as np
from typing_extensions import override

import pelutils._c as c_utils
from pelutils.types import BoolArray, IntArray


class SparseGridBlobDetection:
    """Detect blobs (continuous regions) in a sparse grid, implemented in C for high performance.

    The grids can have an arbitrary number of dimensions, but a common usecase might be in image analysis.
    Imaging thresholding an image based on pixel values. This class offers blazingly fast detection of all
    blobs in the resulting boolean image.

    While images are a prime use case, this class works for any dimensionality of arrays.
    It provides two methods: ``find_all_blobs`` and ``find_single_blob``. The first, as demonstrated above, detects,
    for each blobs, all pixels belonging to that blob. The second finds only a single blob and optionally accepts a
    starting pixel.

    Adjacency is defined by a plus-shaped kernel (generalised to the dimensions of the array), not a solid square-shaped
    kernel. To get the behaviour of a square-shaped kernel, run a dilation with a square kernel over the array first.

    Note that this class is stateful, meaning that for each call to either of the afforementioned methods, trying to
    detected an already detected blob will raise a ``RuntimeError``.

    Parameters
    ----------
    grid_coords : IntArray
        Coordinates in the grid that are part of any blob. For an ``d``-dimensional grid, it has shape ``n x d`` where
        ``n`` is the number of nodes in the grid belonging to any blob. For a grid representated by a boolean numpy
        array, the coordinates can be gotten with ``np.column_stack(np.where(grid))``.

        Note that even though ``grid_coords`` commonly would represent axis coordinates in a numpy array,
        negative coordinates are fully supported.

    wrap_axes : dict[int, int] | None, optional
        A dictionary mapping axis numbers to their corresponding axis lengths
        in the grid. Values will be wrapped on that axis. Negative axis numbers are supported.

        As an example, if ``wrap_axes = {2: 10}``, the third column in ``grid_coords`` will be wrapped to
        the range (0, 9), and the coordinates 0 and 9 will be considered next to each other. This is
        effectively the same as doing ``grid_coords[:, 2] %= 10``, and pretending the ends touch each other.
        Axis lengths must be less than ``2**63``, and a length of 0 means that the axis is not wrapped.
    """

    def __init__(self, grid_coords: IntArray, wrap_axes: dict[int, int] | None = None):
        """Initialise the blob detection by building necessary data structures."""
        self._validate_grid_coords(grid_coords)

        # Ensure correct dtype and make a copy to prevent both inside and outside changes to the array unintentionally causing a ruckus
        self._grid_coords = grid_coords.astype(np.int64).copy()
        # Boolean array of visited nodes
        # After each call to `find_blob`, the found indices are set to True
        self._visited = np.zeros(self._grid_coords.shape[0], dtype=bool)
        # Next row in _grid_coords from which to start a search
        self._next_index = 0
        # For each axes that should be wrapped, the size of the axis in the grid is stored
        # For axes which should not be wrapped, 0 is used
        self._wrap_axis_sizes = np.zeros(self._grid_coords.shape[1], dtype=np.uint64)
        wrap_axes = wrap_axes or dict()
        for axis, axis_size in wrap_axes.items():
            # Larger sizes would be negative in C
            if not 0 <= axis_size <= np.iinfo(np.int64).max:
                raise ValueError(f"Length of wrapped axis {axis} must be non-negative and less than 2**63, not {axis_size}")
            self._wrap_axis_sizes[axis] = axis_size

        # The pointers array is used to store pointers from objects allocated in the C code and pass them between calls
        # This is very ugly and hacky but it works and is arguably simpler that using the Python C API correctly in this
        # use case - at least I'm lazy enough to assume so
        # This first element is the pointer to the coord-to-index lookup table
        # Zeroed, so that __del__ frees nothing if the table is never built
        self._pointers = np.zeros(1, dtype=np.uint64)

        self._index_args = c_utils.ArrayArgs(self._grid_coords)
        self._pointer_args = c_utils.ArrayArgs(self._pointers)
        self._wrap_axis_sizes_args = c_utils.ArrayArgs(self._wrap_axis_sizes)
        _c.build_lookup_table(
            self._pointer_args.array_ptr,
            self._wrap_axis_sizes_args.array_ptr,
            self._index_args.array_ptr,
            self._grid_coords.shape[0],
            self._grid_coords.shape[1],
        )

    @property
    def done(self) -> bool:
        """True if all coordinates have been explored and there are no more blobs to discover."""
        return self._next_index == len(self._grid_coords)

    @property
    def next_index(self) -> int:
        """Return the index of the first unvisited coordinate.

        This starts at ``0`` and advances as blobs are detected, whether by :meth:`find_single_blob` or :meth:`find_all_blobs`.
        It reaches ``len(grid_coords)`` when all coordinates have been visited, and there are no more blobs to be found.
        This is equivalent to :meth:`done` being ``True``.

        When a blob is detected, if the current value is part of that blob, it will increase to the index of the first coordinate
        which has not been visited.
        """
        return self._next_index

    @property
    def visited_coords(self) -> BoolArray:
        """Return 1D boolean array of length ``len(grid_coords)`` indicating which grid coordinates have been visited."""
        visited_coords = self._visited.view()
        visited_coords.flags.writeable = False
        return visited_coords

    def _validate_grid_coords(self, grid_coords: IntArray):
        """Raise an exception if given ``grid_coords`` are invalid."""
        if not np.issubdtype(grid_coords.dtype, np.integer):
            raise TypeError(f"`grid_coords` must have an integer dtype, not {grid_coords.dtype}")
        if len(grid_coords.shape) != 2:
            raise ValueError(f"`grid_coords` must have shape n x d but has {len(grid_coords.shape)} axes")
        if grid_coords.shape[1] == 0:
            raise ValueError("Coordinates cannot be 0-dimensional")

    def _mark_visited(self, indices: IntArray):
        self._visited[indices] = True
        while self._next_index < len(self._visited) and self._visited[self._next_index]:
            self._next_index += 1

    def find_single_blob(self, init_index: int | None = None) -> IntArray:
        """Detect one blob starting at ``grid_coords[init_index]``, or ``grid_coords[self.next_index]`` if ``init_index`` is not provided.

        Return the index of each row in ``grid_coords`` which is part of the blob.
        """
        init_index = self.next_index if init_index is None else operator.index(init_index)
        if not 0 <= init_index < len(self._grid_coords):
            raise IndexError(f"Cannot start blob search from index {init_index} as there are only {len(self._grid_coords)} coordinates")
        if self._visited[init_index]:
            raise RuntimeError(f"Blob at index {init_index} ({self._grid_coords[init_index]}) has already been visited")
        blob_indices: list[int] = list()
        _c.find_blob(
            self._pointer_args.array_ptr,
            self._wrap_axis_sizes_args.array_ptr,
            self._index_args.array_ptr,
            init_index,
            self._grid_coords.shape[0],
            self._grid_coords.shape[1],
            blob_indices,
        )

        blob_indices_arr = np.array(blob_indices)
        self._mark_visited(blob_indices_arr)
        return blob_indices_arr

    def find_all_blobs(self) -> list[IntArray]:
        """Detect all blobs in ``grid_coords``.

        For each detected blob, an array is returned containing the rows in ``grid_coords`` which are part of that blob.
        """
        if len(self._grid_coords) == 0:
            return list()
        if self.done:
            raise RuntimeError("Blob detection has already been run")

        indices = np.array([], dtype=np.int64)
        blobs: list[IntArray] = list()
        while not self.done:
            indices = self.find_single_blob()
            blobs.append(indices)
            self._mark_visited(indices)

        return blobs

    def __del__(self):
        """Free the lookup table when the instance is no longer referenced to prevent memory leak."""
        try:
            _c.free_lookup_table(self._pointer_args.array_ptr)
        except AttributeError:
            # If the error happens early in init (e.g. wrong call to __init__), _pointer_args has not yet been defined,
            # and the lookup table has not been created
            pass

    def __copy__(self):
        """Prevent shallow copies of the C-backed detector."""
        raise TypeError("SparseGridBlobDetection instances cannot be copied or pickled")

    def __deepcopy__(self, memo: dict[int, object]):
        """Prevent deep copies of the C-backed detector."""
        raise TypeError("SparseGridBlobDetection instances cannot be copied or pickled")

    @override
    def __reduce__(self):
        """Prevent pickling of the C-backed detector."""
        raise TypeError("SparseGridBlobDetection instances cannot be copied or pickled")

    @override
    def __reduce_ex__(self, protocol: SupportsIndex):
        """Prevent protocol-specific pickling of the C-backed detector."""
        raise TypeError("SparseGridBlobDetection instances cannot be copied or pickled")
