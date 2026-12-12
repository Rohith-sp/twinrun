"""Validation of proposed model output, not a security sandbox."""

import ast
import builtins

import cobol_rt as _runtime

_RUNTIME_NAMES = set(_runtime.__all__)


def _bound_names(tree: ast.AST) -> set[str]:
    """Collect names the module may legitimately reference.

    This is deliberately permissive: parameters, assignment targets, loop
    variables and comprehension bindings all count. The goal is to catch a
    hallucinated callee (for example ``main_logic``) before execution, not to
    perform full scope analysis.
    """
    names = set(dir(builtins))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
            if not isinstance(node, ast.ClassDef):
                names.update(argument.arg for argument in node.args.args)
                names.update(argument.arg for argument in node.args.kwonlyargs)
                names.update(argument.arg for argument in node.args.posonlyargs)
        elif isinstance(node, ast.Lambda):
            names.update(argument.arg for argument in node.args.args)
            names.update(argument.arg for argument in node.args.kwonlyargs)
            names.update(argument.arg for argument in node.args.posonlyargs)
        elif isinstance(node, ast.Import):
            names.update(alias.asname or alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.update(alias.asname or alias.name for alias in node.names)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            names.add(node.id)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            names.add(node.name)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            names.update(node.names)
    return names


def validate_module(code: str) -> str:
    """Validate a fully assembled module, where all callees must exist."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        raise ValueError("invalid Python") from exc
    bound = _bound_names(tree)
    for node in ast.walk(tree):
        if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                and node.value.id == "cobol_rt" and node.attr not in _RUNTIME_NAMES):
            raise ValueError(f"undefined cobol_rt member: {node.attr}")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id not in bound:
            raise ValueError(f"undefined call target: {node.func.id}")
    return code


_INDEX_OPS = (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod)


def _integer_names(tree: ast.AST) -> set[str]:
    """Names that only ever hold plain integers built from counters and literals.

    Fixed point over every binding: a name is an integer name only if each value
    bound to it is itself integer-clean (int literals, other integer names,
    len(...), arithmetic of those) or it is a loop over range(<clean>). Function
    parameters and anything derived from a subscript, attribute or other call
    (state['FIELD'], cobol_rt results, Decimal) are never integer names.
    """
    bindings, excluded = {}, set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            excluded.update(a.arg for a in node.args.args + node.args.kwonlyargs + node.args.posonlyargs)
            if node.args.vararg:
                excluded.add(node.args.vararg.arg)
            if node.args.kwarg:
                excluded.add(node.args.kwarg.arg)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    bindings.setdefault(target.id, []).append(node.value)
                else:
                    # Tuple unpacking rebinds names; subscript targets (rows[i] = x) do not.
                    excluded.update(n.id for n in ast.walk(target)
                                    if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store))
        elif isinstance(node, (ast.AugAssign, ast.AnnAssign)) and isinstance(node.target, ast.Name):
            bindings.setdefault(node.target.id, []).append(node.value if node.value is not None else ast.Constant(None))
        elif isinstance(node, (ast.For, ast.comprehension)):
            names = [n.id for n in ast.walk(node.target) if isinstance(n, ast.Name)]
            is_range = (isinstance(node.target, ast.Name) and isinstance(node.iter, ast.Call)
                        and isinstance(node.iter.func, ast.Name) and node.iter.func.id == "range")
            # range(a, b, c) yields integers iff every bound is integer-clean.
            value = ast.Constant(None)
            if is_range and node.iter.args and not node.iter.keywords:
                value = node.iter.args[0]
                for argument in node.iter.args[1:]:
                    value = ast.BinOp(value, ast.Add(), argument)
            for name in names:
                bindings.setdefault(name, []).append(value)
        elif isinstance(node, (ast.With, ast.ExceptHandler, ast.NamedExpr, ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal)):
            excluded.update(n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store))
            if isinstance(node, ast.ExceptHandler) and node.name:
                excluded.add(node.name)
    names = set(bindings) - excluded
    changed = True
    while changed:
        changed = False
        for name in list(names):
            if not all(_integer_clean(value, names) for value in bindings[name]):
                names.discard(name)
                changed = True
    return names


def _integer_clean(node: ast.AST, names: set[str]) -> bool:
    if isinstance(node, ast.Constant):
        return type(node.value) is int
    if isinstance(node, ast.Name):
        return node.id in names
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return _integer_clean(node.operand, names)
    if isinstance(node, ast.BinOp) and isinstance(node.op, _INDEX_OPS):
        return _integer_clean(node.left, names) and _integer_clean(node.right, names)
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "len"
            and len(node.args) == 1 and not node.keywords):
        return True  # len() is an int whatever its argument
    return False


def validate_translation(result: object) -> dict:
    if not isinstance(result, dict):
        raise ValueError("translation must be an object")
    code, lines, assumptions = result.get("python"), result.get("source_lines"), result.get("assumptions")
    if not isinstance(code, str) or not code.strip():
        raise ValueError("translation must contain Python")
    if (not isinstance(lines, list) or len(lines) != 2
            or any(type(n) is not int for n in lines)
            or lines[0] < 1 or lines[1] < lines[0]):
        raise ValueError("invalid source line range")
    if not isinstance(assumptions, list) or any(not isinstance(item, str) for item in assumptions):
        raise ValueError("assumptions must be a list of strings")
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        raise ValueError("invalid Python") from exc
    forbidden = {"round", "float", "complex", "pow"}
    # Plain integer arithmetic on counters and indices keeps code readable;
    # anything touching a COBOL field value must still go through cobol_rt.
    integers = _integer_names(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.AugAssign):
            if not (isinstance(node.target, ast.Name) and node.target.id in integers
                    and isinstance(node.op, _INDEX_OPS) and _integer_clean(node.value, integers)):
                raise ValueError("augmented arithmetic on COBOL values must use cobol_rt")
        if isinstance(node, ast.BinOp):
            constant_text = (isinstance(node.op, ast.Add)
                             and isinstance(node.left, ast.Constant) and isinstance(node.left.value, str)
                             and isinstance(node.right, ast.Constant) and isinstance(node.right.value, str))
            if not constant_text and not _integer_clean(node, integers):
                raise ValueError("numeric arithmetic on COBOL values must use cobol_rt")
        if isinstance(node, ast.Constant) and isinstance(node.value, (float, complex)):
            raise ValueError("float and complex literals are not supported")
        # Reject references, not merely direct calls: f = float is still a bypass.
        if isinstance(node, ast.Name) and node.id in forbidden | {"__builtins__"}:
            raise ValueError("round and float are not supported")
        if isinstance(node, ast.Attribute) and node.attr in forbidden | {"__float__"}:
            raise ValueError("raw numeric conversion is not supported")
        if isinstance(node, ast.ImportFrom) and node.module in {"builtins", "__builtin__"}:
            if any(alias.name in forbidden | {"*"} for alias in node.names):
                raise ValueError("raw numeric imports are not supported")
        if isinstance(node, ast.ImportFrom) and node.module == "cobol_rt":
            for alias in node.names:
                if alias.name not in _RUNTIME_NAMES:
                    raise ValueError(f"unknown cobol_rt import: {alias.name}")
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr"
                and len(node.args) > 1 and isinstance(node.args[1], ast.Constant)
                and node.args[1].value in forbidden):
            raise ValueError("raw numeric aliases are not supported")
        if isinstance(node, (ast.BinOp, ast.AugAssign)) and isinstance(node.op, ast.Div):
            raise ValueError("raw division must use the decimal runtime")
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
            # Even an integer base can produce a float with a dynamic/negative exponent.
            if not isinstance(node.right, ast.Constant) or type(node.right.value) is not int or node.right.value < 0:
                raise ValueError("unsafe exponent must use the decimal runtime")
    return {"python": code, "source_lines": lines, "assumptions": assumptions}
