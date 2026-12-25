"""Functions in a pasted JavaScript or TypeScript file, for app/code_shrink.py. No model, no network.

tree-sitter parses the file; a file it cannot parse without an error is left alone. So is every file
when the parser is not installed. The TypeScript grammar reads plain JavaScript too: the TSX one is tried
first because it also reads JSX, then the plain one for old-style `<T>value` casts.

A function is an entry when it has a name to ask about: declarations, methods, class fields, object
members and `const name = ...`, including wrapped ones such as `const Row = memo((props) => {...})`.
Functions inside one belong to it. Unnamed callbacks (`app.get("/x", (req, res) => {...})`) are never
shortened, but named functions inside them are entries.
"""
import re
from collections import namedtuple
from functools import lru_cache

OMITTED = "{ /* body omitted */ }"
FENCE = re.compile(r"\s*(?:`{3,}|~{3,})[ \t]*(?:(?:js|jsx|mjs|cjs|javascript|ts|tsx|mts|cts|typescript|node)\b[^\n]*)?\n",
                   re.I)  # an unlabelled fence may hold anything, so it is tried
STACK = re.compile(r"^[^\n]*(?:Error|Exception|Warning)\b[^\n]*\n(?:[^\n]+\n){0,4}?(?:[ \t]+at [^\n]+(?:\n|\Z))+", re.M)

# name, class name or None, names it mentions, start and end of its {body}, lines of code in the body
Function = namedtuple("Function", "name owner uses start end lines")

_DECLARED = {"function_declaration", "generator_function_declaration", "method_definition"}
_VALUES = {"arrow_function", "function_expression", "generator_function"}
_CLASSES = {"class_declaration", "abstract_class_declaration", "class"}
_NAMES = {"identifier", "property_identifier", "shorthand_property_identifier", "private_property_identifier"}


@lru_cache(maxsize=1)
def _parsers():
    try:
        import tree_sitter
        import tree_sitter_typescript as grammar
        return [tree_sitter.Parser(tree_sitter.Language(language()))
                for language in (grammar.language_tsx, grammar.language_typescript)]
    except (ImportError, OSError, ValueError):  # not installed, or a version that does not match
        return []


def parse(source):
    """The syntax tree, or None if the text is not valid JavaScript or TypeScript."""
    raw = source.encode("utf-8", "surrogatepass")
    for parser in _parsers():
        tree = parser.parse(raw)
        if not tree.root_node.has_error:
            return tree
    return None


def _text(node):
    return node.text.decode("utf-8", "replace") if node is not None else ""


def _name(node):
    """The name a function is reached by: `a.b.save = ...` is asked about as "save"."""
    if node is not None and node.type == "member_expression":
        node = node.child_by_field_name("property")
    return _text(node).strip("\"'").lstrip("#") if node is not None else ""


def _named_value(node):
    """(name, value) if this node gives a value a name."""
    if node.type in ("variable_declarator", "public_field_definition"):
        return _name(node.child_by_field_name("name")), node.child_by_field_name("value")
    if node.type == "pair":
        return _name(node.child_by_field_name("key")), node.child_by_field_name("value")
    if node.type == "assignment_expression":
        return _name(node.child_by_field_name("left")), node.child_by_field_name("right")
    return "", None


def _function_in(value):
    """The function a value is, or the one passed to the call it is: memo(fn), debounce(fn, 50)."""
    for _ in range(3):  # memo(forwardRef(fn))
        if value is None or value.type in _VALUES:
            return value
        if value.type != "call_expression":
            return None
        arguments = value.child_by_field_name("arguments")
        calls = [a for a in arguments.named_children if a.type in _VALUES or a.type == "call_expression"] if arguments else []
        value = calls[0] if calls else None
    return None


def _uses(node):
    """Every name the function mentions: calls, properties, components, shorthand members."""
    names, todo = set(), [node]
    while todo:
        n = todo.pop()
        if n.type in _NAMES:
            names.add(_text(n).lstrip("#"))
        todo.extend(n.named_children)
    return names


def functions(source):
    """The named functions of a file, in order, or [] if it does not parse."""
    tree = parse(source)
    if tree is None:
        return []
    raw = source.encode("utf-8", "surrogatepass")
    at = (lambda b: b) if len(raw) == len(source) else (lambda b: len(raw[:b].decode("utf-8", "surrogatepass")))
    out, todo = [], [(tree.root_node, None)]
    while todo:
        node, owner = todo.pop()
        name, whole = "", node
        if node.type in _DECLARED:
            name, found = _name(node.child_by_field_name("name")), node
        else:
            name, value = _named_value(node)
            found = _function_in(value) if name else None
        body = found.child_by_field_name("body") if found is not None else None
        if name and body is not None:
            code = [c for c in body.named_children if c.type != "comment"] if body.type == "statement_block" else []
            lines = code[-1].end_point[0] - code[0].start_point[0] + 1 if code else 0
            out.append(Function(name, owner, _uses(whole), at(body.start_byte), at(body.end_byte), lines))
            continue
        if node.type in _CLASSES:
            owner = _name(node.child_by_field_name("name")) or owner
        todo.extend((child, owner) for child in reversed(node.named_children))
    return out
