from ast import literal_eval

import agentspeak as asp
from agentspeak.lexer import TokenType


def parse_literal(msg):
    """Parse a complete serialized literal into its functor and arguments."""
    if not isinstance(msg, str):
        raise ValueError("Literal must be a string")
    return _parse_literal(msg.strip(), {})


def _parse_literal(msg, variables):
    functor, separator, args_str = msg.partition("(")
    if not TokenType.functor.value.re.fullmatch(functor.strip()):
        raise ValueError("Invalid literal functor")
    functor = functor.strip()
    if not separator:
        return functor, ()
    if not args_str.endswith(")"):
        raise ValueError("Invalid or incomplete literal")
    args = tuple(_parse_arg(arg, variables) for arg in _split_args(args_str[:-1]))
    return functor, args


def _split_args(s):
    """Split arguments respecting quoted strings and nested structures."""
    args = []
    current = []
    stack = []
    quote = None
    escaped = False
    closing = {")": "(", "]": "[", "}": "{"}

    for char in s:
        if quote is not None:
            current.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            continue

        if char in ('"', "'"):
            quote = char
            current.append(char)
            continue

        if char in "([{":
            stack.append(char)
        elif char in closing:
            if not stack or stack[-1] != closing[char]:
                raise ValueError("Unbalanced delimiters in arguments")
            stack.pop()

        if char == "," and not stack:
            arg = "".join(current).strip()
            if not arg:
                raise ValueError("Empty argument")
            args.append(arg)
            current = []
        else:
            current.append(char)

    if quote is not None:
        raise ValueError("Unterminated string in arguments")
    if stack:
        raise ValueError("Unbalanced delimiters in arguments")

    arg = "".join(current).strip()
    if arg:
        args.append(arg)
    elif args:
        raise ValueError("Missing final argument")
    return args


def _parse_arg(s, variables):
    """Convert a single serialized argument to the appropriate Python/agentspeak type."""
    s = s.strip()
    if TokenType.variable.value.re.fullmatch(s):
        if s == "_":
            return asp.Wildcard()
        if s not in variables:
            variables[s] = asp.Var()
        return variables[s]
    if s == "true":
        return True
    if s == "false":
        return False
    try:
        return literal_eval(s)
    except (ValueError, SyntaxError):
        pass
    if s.startswith("[") and s.endswith("]"):
        return [_parse_arg(arg, variables) for arg in _split_args(s[1:-1])]
    functor, args = _parse_literal(s, variables)
    return asp.Literal(functor, args)


def as_agentspeak_term(term):
    """Convert Python lists to AgentSpeak lists for runtime unification."""
    if isinstance(term, asp.Literal):
        return asp.Literal(
            term.functor,
            (as_agentspeak_term(arg) for arg in term.args),
            term.annots,
        )
    if isinstance(term, (list, tuple)):
        return tuple(as_agentspeak_term(item) for item in term)
    if isinstance(term, (dict, set)):
        raise ValueError("Dictionaries and sets are not AgentSpeak terms")
    return term
