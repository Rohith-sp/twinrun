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
    for node in ast.walk(tree):
        if isinstance(node, ast.AugAssign):
            raise ValueError("augmented arithmetic must use cobol_rt")
        if isinstance(node, ast.BinOp):
            constant_text = (isinstance(node.op, ast.Add)
                             and isinstance(node.left, ast.Constant) and isinstance(node.left.value, str)
                             and isinstance(node.right, ast.Constant) and isinstance(node.right.value, str))
            if not constant_text:
                raise ValueError("numeric arithmetic must use cobol_rt")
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
