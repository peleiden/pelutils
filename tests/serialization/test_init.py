from datetime import date
from pathlib import Path

import numpy as np
import pytest
import torch
from pydantic import ValidationError, field_serializer
from pydantic_core import PydanticSerializationError

from pelutils.serialization import UniversalJsonModel
from pelutils.serialization._pretty_json import _PICKLE_PREFIX, pickle_encode
from pelutils.tests import UnitTestCollection
from pelutils.types import FloatArray


class DeepCollection(UniversalJsonModel):
    np_arr: FloatArray
    tensor: torch.Tensor


class Collection(UniversalJsonModel):
    string: str
    list_of_floats: list[float]
    tuple_of_floats: tuple[float, ...]
    tuple_of_ints: tuple[int, ...]
    collection: DeepCollection


class WhackStorage(UniversalJsonModel):
    """Whack struct with lots of nested non-native data types."""

    date: date
    np_arr: FloatArray
    tensor: torch.Tensor
    collection: Collection


class IntegerModel(UniversalJsonModel):
    value: int


class StringsModel(UniversalJsonModel):
    text: str
    texts: list[str]
    mapping: dict[str, str]
    array: FloatArray


class _RunsOnUnpickle:
    """Raises if unpickled, so tests fail if a string is loaded as a pickle."""

    def __reduce__(self):  # ruff: ignore[missing-return-annotation-for-special-method]
        return (_fail_unpickle, ())


class _Opaque:
    """Value unknown to Pydantic, so it is pickled."""

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _Opaque)

    def __hash__(self) -> int:
        return 0


def _fail_unpickle():
    raise AssertionError("A string was unpickled")


class SerializerWarningModel(UniversalJsonModel):
    value: int

    @field_serializer("value", return_type=int)
    def serialize_value(self, value: int) -> str:
        return str(value)


data = WhackStorage(
    date=date(2026, 1, 1),
    np_arr=np.arange(5, dtype=np.float16),
    tensor=torch.ones(50)[::3],
    collection=Collection(
        string="Hello There",
        list_of_floats=[1.0, 2.0, 3.0],
        tuple_of_floats=(0.1, 0.2, 0.3),
        tuple_of_ints=tuple(range(500)),
        collection=DeepCollection(
            np_arr=np.arange(10),
            tensor=torch.zeros(0, dtype=bool),  # ty: ignore[no-matching-overload]
        ),
    ),
)


class TestUniversalJsonModel(UnitTestCollection):
    def test_to_json_dict_forwards_model_dump_kwargs(self):
        json_dict = data.to_json_dict(exclude={"date"})

        assert "date" not in json_dict
        assert json_dict["np_arr"].startswith(f"{_PICKLE_PREFIX}:")

    @pytest.mark.parametrize("kwarg", ["mode", "fallback"])
    def test_to_json_dict_rejects_fixed_kwargs(self, kwarg: str):
        with pytest.raises(TypeError, match="fixed"):
            data.to_json_dict(**{kwarg: None})

    def test_to_json_dict_forwards_model_dump_warnings(self):
        model = SerializerWarningModel(value=1)

        with pytest.raises(PydanticSerializationError, match="serializer warnings"):
            model.to_json_dict(warnings="error")

    def test_from_json_dict_forwards_model_validate_kwargs(self):
        assert IntegerModel.from_json_dict({"value": "1"}).value == 1

        with pytest.raises(ValidationError):
            IntegerModel.from_json_dict({"value": "1"}, strict=True)

    def test_pickle_prefixed_strings_load_as_strings(self):
        payload = pickle_encode(_RunsOnUnpickle())
        texts = [payload, f"{_PICKLE_PREFIX}::{payload}", f"{_PICKLE_PREFIX}:", f"{_PICKLE_PREFIX}", "plain"]
        model = StringsModel(text=payload, texts=texts, mapping={payload: payload}, array=np.arange(3.0))
        path = Path(self.test_dir) / "strings.json"
        model.save(path)
        loaded = StringsModel.load(path)
        assert loaded.text == payload
        assert loaded.texts == texts
        assert loaded.mapping == {payload: payload}
        assert (loaded.array == model.array).all()

    def test_pickled_values_in_tuple_keys(self):
        class TupleKeys(UniversalJsonModel):
            mapping: dict[tuple[int, _Opaque], int]

        key = TupleKeys(mapping={(1, _Opaque()): 3}).to_json_dict()["mapping"].popitem()[0]
        assert key == f"1,{pickle_encode(_Opaque())}"

    def test_load_files_without_escaped_strings(self):
        # Files written before strings were escaped
        json_dict = {"text": "a", "texts": [], "mapping": {}, "array": pickle_encode(np.arange(3.0))}
        assert (StringsModel.from_json_dict(json_dict).array == np.arange(3.0)).all()

    def test_save_load(self):
        # Test save and load with custom file name
        save_path = Path(self.test_dir) / "subdir 1" / "subdir 2" / "bollocks.json"
        data.save(save_path)
        assert '"date": "2026-01-01"' in save_path.read_text()  # Ensure that dates get serialised to strings
        WhackStorage.load(save_path)
        loaded = WhackStorage.load(save_path)
        assert data.date == loaded.date
        assert (data.np_arr == loaded.np_arr).all()
        assert data.np_arr.dtype == loaded.np_arr.dtype
        assert (data.tensor == loaded.tensor).all()
        assert data.tensor.dtype is loaded.tensor.dtype
        assert data.collection.string == loaded.collection.string
        assert data.collection.list_of_floats == data.collection.list_of_floats
        assert data.collection.tuple_of_floats == data.collection.tuple_of_floats
        assert data.collection.tuple_of_ints == data.collection.tuple_of_ints
        assert (data.collection.collection.np_arr == loaded.collection.collection.np_arr).all()
        assert data.collection.collection.np_arr.dtype == loaded.collection.collection.np_arr.dtype
        assert (data.collection.collection.tensor == loaded.collection.collection.tensor).all()
        assert data.collection.collection.tensor.dtype is loaded.collection.collection.tensor.dtype

        # Check that corrupted data raises a ValueError
        json_content = save_path.read_text()
        json_content = json_content.replace(_PICKLE_PREFIX, f"_{_PICKLE_PREFIX}")
        save_path.write_text(json_content)
        with pytest.raises(ValueError):
            WhackStorage.load(save_path)
