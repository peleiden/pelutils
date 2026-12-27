import copy
import pickle

import numpy as np
import pytest

from pelutils.array import SparseGridBlobDetection


class TestSparseGridBlobDetection:
    simple_grid = np.array([0, 0, 1, 1, 1, 0], dtype=bool)
    fancy_grid = np.array(
        [
            [1, 0, 0, 1, 1, 0],
            [1, 0, 1, 0, 1, 0],
            [1, 1, 0, 1, 1, 0],
            [0, 0, 0, 1, 0, 0],
            [1, 0, 0, 1, 0, 0],
            [1, 0, 0, 1, 1, 1],
            [0, 0, 0, 0, 0, 0],
        ],
        dtype=bool,
    )

    def test_error_handling(self):
        with pytest.raises(TypeError):
            SparseGridBlobDetection(np.array([[1.0]]))
        with pytest.raises(ValueError):
            SparseGridBlobDetection(np.array([1]))
        with pytest.raises(ValueError):
            SparseGridBlobDetection(np.array([[]], dtype=int))
        SparseGridBlobDetection(np.array([[1, 2], [2, 3]], dtype=np.uint8))

    def test_cannot_copy_or_pickle(self):
        detector = SparseGridBlobDetection(np.array([[0], [1]]))

        with pytest.raises(TypeError, match="cannot be copied or pickled"):
            copy.copy(detector)
        with pytest.raises(TypeError, match="cannot be copied or pickled"):
            copy.deepcopy(detector)
        with pytest.raises(TypeError, match="cannot be copied or pickled"):
            pickle.dumps(detector)

    def test_empty_grid(self):
        detector = SparseGridBlobDetection(np.empty((0, 5), dtype=int))
        assert detector.done
        assert len(detector.find_all_blobs()) == 0
        assert detector.done
        assert len(detector.find_all_blobs()) == 0
        detector = SparseGridBlobDetection(np.empty((0, 5), dtype=int))
        with pytest.raises(IndexError):
            detector.find_single_blob(0)

    def test_simple_grid(self):
        indices = np.column_stack(np.where(self.simple_grid))
        detector = SparseGridBlobDetection(indices)
        assert not detector.done
        blob = detector.find_single_blob(0)
        assert detector.done
        assert len(blob) == 3
        assert (self.simple_grid[indices[blob, 0]] == 1).all()

        # Finding the same blob should cause an error as it has already been detected
        with pytest.raises(RuntimeError):
            detector.find_single_blob(1)
        with pytest.raises(RuntimeError):
            detector.find_all_blobs()

    def test_state_properties(self):
        coords = np.array([[0], [1], [3], [4]])
        detector = SparseGridBlobDetection(coords)
        visited_coords = detector.visited_coords

        assert detector.next_index == 0
        assert visited_coords.dtype == bool
        assert np.array_equal(visited_coords, [False, False, False, False])
        assert not visited_coords.flags.writeable
        with pytest.raises(ValueError):
            visited_coords[0] = True

        assert np.array_equal(detector.find_single_blob(), [0, 1])
        assert detector.next_index == 2
        assert np.array_equal(visited_coords, [True, True, False, False])

        assert np.array_equal(detector.find_single_blob(), [2, 3])
        assert detector.next_index == 4
        assert np.array_equal(visited_coords, [True, True, True, True])

        coords = np.array([[0, 1], [2, 3], [1, 1], [3, 3], [-5, -5]])
        detector = SparseGridBlobDetection(coords)
        assert np.array_equal(detector.find_single_blob(3), [3, 1])
        assert detector.next_index == 0
        assert np.array_equal(detector.visited_coords, [False, True, False, True, False])
        detector.find_single_blob()
        assert detector.next_index == 4

    def test_fancy_grid(self):
        indices = np.column_stack(np.where(self.fancy_grid))
        detector = SparseGridBlobDetection(indices)
        assert not detector.done
        blobs = detector.find_all_blobs()
        assert detector.done
        assert detector._visited.all()
        assert len(blobs) == 4
        assert sorted([len(blob) for blob in blobs]) == [1, 2, 4, 10]

        for blob in blobs:
            assert self.fancy_grid[*indices[blob].T].all()

        with pytest.raises(RuntimeError):
            detector.find_all_blobs()
        with pytest.raises(RuntimeError):
            detector.find_single_blob(0)

    def test_negative_indices(self):
        """Test that using negative indices produce the same results."""
        indices = np.column_stack(np.where(self.fancy_grid))
        pos_detector = SparseGridBlobDetection(indices)
        neg_detector = SparseGridBlobDetection(indices - 10)
        for pos_blob, neg_blob in zip(pos_detector.find_all_blobs(), neg_detector.find_all_blobs(), strict=True):
            assert (pos_blob == neg_blob).all()

    def test_wrapping(self):
        indices = np.column_stack(np.where(self.fancy_grid))
        detector = SparseGridBlobDetection(indices, wrap_axes={1: self.fancy_grid.shape[1]})
        assert not detector.done
        blobs = detector.find_all_blobs()
        assert detector.done
        assert detector._visited.all()
        assert len(blobs) == 3
        assert sorted([len(blob) for blob in blobs]) == [1, 4, 12]

        # Check that saying that the axis is larger than it is creates implicit padding, effectively preventing wrapping
        detector = SparseGridBlobDetection(indices, wrap_axes={1: self.fancy_grid.shape[1] + 1})
        blobs = detector.find_all_blobs()
        assert detector._visited.all()
        assert len(blobs) == 4
        assert sorted([len(blob) for blob in blobs]) == [1, 2, 4, 10]

        # Check that negative coordinates have no impact
        pos_detector = SparseGridBlobDetection(indices, wrap_axes={1: self.fancy_grid.shape[1]})
        neg_indices = indices.copy()
        neg_indices[:, 0] -= 2  # Subtract an arbitrary amount - results should be unaffected
        neg_indices[:, 1] -= 5 * self.fancy_grid.shape[1]  # Subtract a whole number of axis sizes
        neg_detector = SparseGridBlobDetection(neg_indices, wrap_axes={1: self.fancy_grid.shape[1]})
        for pos_blob, neg_blob in zip(pos_detector.find_all_blobs(), neg_detector.find_all_blobs(), strict=True):
            assert (pos_blob == neg_blob).all()
        assert neg_detector._visited.all()

    def test_invalid_start_index(self):
        detector = SparseGridBlobDetection(np.array([[0, 0], [0, 1], [5, 5]]))
        for index in (-1, -3, 3):
            with pytest.raises(IndexError):
                detector.find_single_blob(index)
        with pytest.raises(TypeError):
            detector.find_single_blob(0.0)  # ty: ignore[invalid-argument-type]
        assert detector.find_single_blob(np.int64(2)).tolist() == [2]  # ty: ignore[invalid-argument-type]

    def test_wrap_axis_size_types(self):
        coords = np.array([[0], [2]])
        assert len(SparseGridBlobDetection(coords, wrap_axes={0: 3.0}).find_all_blobs()) == 1  # ty: ignore[invalid-argument-type]
        assert len(SparseGridBlobDetection(coords, wrap_axes={0: 0}).find_all_blobs()) == 2

    @pytest.mark.parametrize("axis_size", [-1, 2**63, 2**64 - 1, float(2**63)])
    def test_invalid_wrap_axis_size(self, axis_size: int):
        with pytest.raises(ValueError, match="wrapped axis"):
            SparseGridBlobDetection(np.array([[0]]), wrap_axes={0: axis_size})

    def test_extreme_coordinates(self):
        """Test that coordinates at the ends of the int64 range neither overflow nor wrap around to each other."""
        lo, hi = np.iinfo(np.int64).min, np.iinfo(np.int64).max
        blobs = SparseGridBlobDetection(np.array([[hi], [lo], [hi - 1]])).find_all_blobs()
        assert [blob.tolist() for blob in blobs] == [[0, 2], [1]]
        # With the largest wrap size, lo + 1 wraps to 0, which is next to the largest wrapped coordinate, hi - 1
        blobs = SparseGridBlobDetection(np.array([[lo + 1], [hi - 1]]), wrap_axes={0: hi}).find_all_blobs()
        assert [blob.tolist() for blob in blobs] == [[0, 1]]

    def test_free_twice(self):
        detector = SparseGridBlobDetection(np.array([[0, 0]]))
        detector.__del__()
        detector.__del__()
        with pytest.raises(RuntimeError, match="lookup table"):
            detector.find_single_blob()

    def test_duplicate_coordinates(self):
        """Test that each row is in exactly one blob, and that only the last row of a duplicate is reached from neighbours."""
        coords = np.array([[0, 1], [0, 0], [0, 0], [5, 5]])
        blobs = SparseGridBlobDetection(coords).find_all_blobs()
        assert [blob.tolist() for blob in blobs] == [[0, 2], [1], [3]]

    def test_duplicate_coordinates_from_wrapping(self):
        """Test that coordinates which only become equal when wrapped are treated as duplicates."""
        coords = np.array([[0], [10], [1]])
        blobs = SparseGridBlobDetection(coords, wrap_axes={0: 10}).find_all_blobs()
        assert [blob.tolist() for blob in blobs] == [[0, 2], [1]]

    def test_random_against_flood_fill(self):
        """Test many coordinates, where claimed slots must not hide other coordinates in the table."""
        rng = np.random.default_rng(0)
        grid = rng.random((80, 80, 3)) < 0.45
        # Shuffling means that coordinates are not claimed in the order they were inserted
        coords = rng.permutation(np.column_stack(np.where(grid)))

        expected: set[frozenset[tuple[int, ...]]] = set()
        remaining = {tuple(int(x) for x in coord) for coord in coords}
        while remaining:
            stack = [remaining.pop()]
            blob = set(stack)
            while stack:
                coord = stack.pop()
                for axis in range(3):
                    for direction in (-1, 1):
                        neighbour = (*coord[:axis], coord[axis] + direction, *coord[axis + 1 :])
                        if neighbour in remaining:
                            remaining.remove(neighbour)
                            blob.add(neighbour)
                            stack.append(neighbour)
            expected.add(frozenset(blob))

        blobs = SparseGridBlobDetection(coords).find_all_blobs()
        assert sum(len(blob) for blob in blobs) == len(coords)
        assert {frozenset(tuple(int(x) for x in coords[i]) for i in blob) for blob in blobs} == expected
