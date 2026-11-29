import agentspeak as asp
import pytest

from spade_bdi.utils import _split_args, parse_literal


@pytest.mark.parametrize(
    "message, expected_functor, expected_args",
    [
        (
            'hello("Hola receptor, soy el emisor")',
            "hello",
            ("Hola receptor, soy el emisor",),
        ),
        ('hello("Hola, mundo", 42)', "hello", ("Hola, mundo", 42)),
        ('hello("a,b,c", "d,e,f")', "hello", ("a,b,c", "d,e,f")),
        ('hello("Texto (con, parentesis)")', "hello", ("Texto (con, parentesis)",)),
        ('hello("Texto ), con coma", 42)', "hello", ("Texto ), con coma", 42)),
        (r'hello("He said \"Hello, world\"")', "hello", ('He said "Hello, world"',)),
        (r'hello("path\\", 42)', "hello", ("path\\", 42)),
        ('hello("")', "hello", ("",)),
        ("hello(1, 2, 3)", "hello", (1, 2, 3)),
        ("values([1, 2, 3], {'a': [4, 5]})", "values", ([1, 2, 3], {"a": [4, 5]})),
        ("hello", "hello", ()),
        ("hello()", "hello", ()),
        ("hello(red)", "hello", (asp.Literal("red"),)),
        (
            'hello(person("John, Smith", address(city)), [red, person(2)], true)',
            "hello",
            (
                asp.Literal(
                    "person",
                    ("John, Smith", asp.Literal("address", (asp.Literal("city"),))),
                ),
                [asp.Literal("red"), asp.Literal("person", (2,))],
                True,
            ),
        ),
    ],
)
def test_parse_literal(message, expected_functor, expected_args):
    functor, args = parse_literal(message)

    assert functor == expected_functor
    assert args == expected_args


@pytest.mark.parametrize(
    "value, expected",
    [
        ('"a,b", 42', ['"a,b"', "42"]),
        ("[1, 2, 3], 42", ["[1, 2, 3]", "42"]),
        ('person("John, Smith", 30), 42', ['person("John, Smith", 30)', "42"]),
        ('["a,b", "c,d"], 42', ['["a,b", "c,d"]', "42"]),
        ("{'a': (1, 2)}, 42", ["{'a': (1, 2)}", "42"]),
        (r"'it\'s, fine', 42", [r"'it\'s, fine'", "42"]),
        ("", []),
        ("   ", []),
    ],
)
def test_split_args(value, expected):
    assert _split_args(value) == expected


@pytest.mark.parametrize(
    "value",
    ['"unterminated', "'unterminated\\", "(1, 2", "[1, 2)", "}", "1,,2", "1,", ",1"],
)
def test_invalid_arguments(value):
    with pytest.raises(ValueError):
        _split_args(value)


@pytest.mark.parametrize(
    "message",
    [
        'hello("unterminated)',
        "hello(1,,2)",
        "hello([1, 2))",
        "hello(1",
        "hello(1)garbage",
        "hello(1)garbage(2)",
        "hello)",
        "hello(1, invalid term)",
        "",
    ],
)
def test_parse_literal_rejects_invalid_arguments(message):
    with pytest.raises(ValueError):
        parse_literal(message)


def test_variables_keep_identity_within_nested_terms():
    _, args = parse_literal("hello(X, nested(X), _, _)")

    assert args[0] is args[1].args[0]
    assert args[2] is not args[3]
