"""Validation of proposed model output, not a security sandbox."""

import ast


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
