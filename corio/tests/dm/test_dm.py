import random
from typing import get_args

import pytest
from cached_classproperty import cached_classproperty
from pydantic import ValidationError

from corio import dm


def test_base_ignores_cached_class_properties():
    class Model(dm.Base):
        value: str

        @cached_classproperty
        def label(cls) -> str:
            return cls.__name__

    assert Model.model_fields.keys() == {"value"}
    assert Model.label == "Model"


def test_base_does_not_provide_command_execution():
    assert "run" not in dir(dm.Base)
    assert "run_subs" not in dir(dm.Base)
    assert "launch" not in dir(dm.Base)
    assert "exit" not in dir(dm.Base)


def test_field_name_is_inferred_from_class_name():
    class UserName(dm.Field):
        ANNOTATION = str

    assert UserName.name == "user_name"


def test_field_name_can_be_explicit():
    class UserName(dm.Field):
        NAME = "display_name"
        ANNOTATION = str

    assert UserName.name == "display_name"


def test_base_uses_field_name_property():
    class UserName(dm.Field):
        ANNOTATION = str

    class Model(dm.Base):
        FIELDS = [UserName]

    assert Model.model_fields.keys() == {"user_name"}


def test_field_requires_an_annotation():
    with pytest.raises(ValueError):
        dm.Field()


def test_field_name_can_fall_back_to_the_class_name():
    class RawName(dm.Field):
        NAME = None
        ANNOTATION = str

    assert RawName.name == "RawName"


def test_field_title_defaults_to_the_field_class_name():
    class Score(dm.Field):
        ANNOTATION = int

    assert Score().title == "Score"


def test_field_title_can_be_disabled():
    class Score(dm.Field):
        ANNOTATION = int
        TITLE = None

    assert Score().title is None


def test_field_title_and_description_are_filled_from_fills():
    class Label(dm.Field):
        ANNOTATION = str
        TITLE = "{thing} label"
        DESCRIPTION = "the {thing} of records"
        FILLS = {"thing": "score"}

    field = Label()
    assert field.title == "score label"
    assert field.description == "the score of records"


def test_field_fills_are_inherited_and_overridable():
    class Parent(dm.Field):
        ANNOTATION = str
        DESCRIPTION = "from {thing}"
        FILLS = {"thing": "parent"}

    class Child(Parent):
        pass

    assert Child().description == "from parent"
    assert Child(fills={"thing": "argument"}).description == "from argument"


def test_field_config_is_merged_into_the_field_info():
    class Aliased(dm.Field):
        ANNOTATION = str
        DEFAULT = "v"
        CONFIG = {"alias": "other"}

    assert Aliased().alias == "other"


def test_field_skips_schema_generation():
    class Hidden(dm.Field):
        ANNOTATION = str
        DEFAULT = "x"
        SKIP_SCHEMA = True

    class Model(dm.Base):
        FIELDS = [Hidden]

    assert "hidden" in Model.model_fields
    assert "hidden" not in Model.model_json_schema()["properties"]
    assert Model().hidden == "x"


def test_optional_fields_default_to_none():
    class Nick(dm.Field):
        ANNOTATION = str | None

    class Model(dm.Base):
        FIELDS = [Nick]

    assert Model().nick is None


def test_non_optional_fields_are_required():
    class Score(dm.Field):
        ANNOTATION = int

    class Model(dm.Base):
        FIELDS = [Score]

    with pytest.raises(ValidationError):
        Model()

    assert Model(score=3).score == 3


def test_class_default_is_applied():
    class Age(dm.Field):
        ANNOTATION = int
        DEFAULT = 42

    class Model(dm.Base):
        FIELDS = [Age]

    assert Model().age == 42


def test_default_argument_overrides_the_class_default():
    class Age(dm.Field):
        ANNOTATION = int
        DEFAULT = 42

    assert Age(default=7).default == 7


def test_base_accepts_a_dict_of_field_classes():
    class Score(dm.Field):
        ANNOTATION = int

    class Model(dm.Base):
        FIELDS = {"custom": Score}

    assert set(Model.model_fields) == {"custom"}

    with pytest.raises(ValidationError):
        Model()


def test_base_accepts_field_instances():
    class Age(dm.Field):
        ANNOTATION = int
        DEFAULT = 42

    class Model(dm.Base):
        FIELDS = [Age(default=1)]

    assert Model().age == 1


def test_field_inheritance_merges_across_bases():
    class Age(dm.Field):
        ANNOTATION = int
        DEFAULT = 42

    class Nick(dm.Field):
        ANNOTATION = str | None

    class Left(dm.Base):
        FIELDS = [Age]

    class Right(dm.Base):
        FIELDS = [Nick]

    class Both(Left, Right):
        pass

    assert set(Both.model_fields) == {"age", "nick"}
    assert Both().nick is None


def test_field_inheritance_lets_the_subclass_override():
    class Age(dm.Field):
        ANNOTATION = int
        DEFAULT = 42

    class Over(dm.Base):
        FIELDS = [Age]

    class Under(Over):
        FIELDS = [Age(default=9)]

    assert Over().age == 42
    assert Under().age == 9


def test_explicit_annotation_wins_over_the_field_definition():
    class Value(dm.Field):
        ANNOTATION = str
        DEFAULT = "from_field"

    class Model(dm.Base):
        value: int = 1
        FIELDS = [Value]

    assert Model.model_fields["value"].annotation is int
    assert Model().value == 1


def make_model(seed: int) -> tuple[type[dm.Base], dict[str, object], dict[str, object]]:
    """

    Build a model from seeded field classes, with expected defaults and required values.

    """
    rng = random.Random(seed)
    classes = []
    defaults = {}
    required = {}

    annotations = [(int, 3), (str, "sample"), (int | None, 3), (str | None, "sample")]

    for index in range(rng.randint(1, 4)):
        name = f"field_{index}"
        annotation, sample = rng.choice(annotations)
        is_optional = type(None) in get_args(annotation)
        attrs = {"ANNOTATION": annotation, "NAME": name}

        if rng.random() < 0.5:
            attrs["DEFAULT"] = sample
            defaults[name] = sample
        elif is_optional:
            defaults[name] = None
        else:
            required[name] = sample

        classes.append(type(f"Field{seed}_{index}", (dm.Field,), attrs))

    model = type(f"Model{seed}", (dm.Base,), {"FIELDS": classes, "__annotations__": {}})
    return model, defaults, required


def test_generated_models_match_their_field_contracts():
    for seed in range(12):
        model, defaults, required = make_model(seed)

        assert set(model.model_fields) == set(defaults) | set(required)

        if required:
            with pytest.raises(ValidationError):
                model()

        instance = model(**required)

        for name, value in defaults.items():
            assert getattr(instance, name) == value

        for name, value in required.items():
            assert getattr(instance, name) == value
            assert model.model_json_schema()["properties"][name] is not None
