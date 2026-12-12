"""Seeded, bounded AST mutation; survivors are not assumed non-equivalent."""

import ast
import copy
import random


def mutants(source: str, cap: int = 12, seed: int = 42) -> list[dict]:
    if cap <= 0:
        return []
    tree = ast.parse(source)
    candidates = []
    for fn in (node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)):
        for node in ast.walk(fn):
            alternatives = []
            if isinstance(node, ast.Compare):
                swap = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt,
                        ast.Eq: ast.NotEq, ast.NotEq: ast.Eq}
                if type(node.ops[0]) in swap:
                    changed = copy.deepcopy(node)
                    changed.ops[0] = swap[type(node.ops[0])]()
                    alternatives.append(("off_by_one", changed))
            if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
                alternatives.append(("sign_drop", copy.deepcopy(node.operand)))
            if isinstance(node, ast.Constant) and type(node.value) is int:
                alternatives.append(("constant_tweak", ast.Constant(node.value + 1)))
            if isinstance(node, ast.If):
                changed = copy.deepcopy(node)
                changed.test = ast.UnaryOp(op=ast.Not(), operand=changed.test)
                alternatives.append(("condition_invert", changed))
                if node.orelse:
                    changed = copy.deepcopy(node)
                    changed.orelse = []
                    alternatives.append(("branch_removal", changed))
            if isinstance(node, ast.keyword) and node.arg == "rounded":
                changed = copy.deepcopy(node)
                changed.value = ast.Constant(False)
                alternatives.append(("rounding_swap", changed))
            if isinstance(node, ast.Call):
                func = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
                if func in {"assign_decimal", "move_numeric"} and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant) and type(node.args[1].value) is int:
                    changed = copy.deepcopy(node)
                    changed.args[1].value += 1
                    alternatives.append(("field_width", changed))
            for operator, replacement in alternatives:
                candidates.append((fn.name, node, operator, replacement))
    random.Random(seed).shuffle(candidates)
    result, seen = [], set()
    for function, target, operator, replacement in candidates:
        memo = {}
        cloned = copy.deepcopy(tree, memo)
        cloned_target = memo[id(target)]
        class Replace(ast.NodeTransformer):
            def generic_visit(self, node):
                if node is cloned_target:
                    return ast.copy_location(copy.deepcopy(replacement), node)
                return super().generic_visit(node)
        mutated = Replace().visit(cloned)
        code = ast.unparse(ast.fix_missing_locations(mutated)) + "\n"
        if code in seen:
            continue
        seen.add(code)
        result.append({"id": f"m{len(result)+1}", "operator": operator,
                       "line": target.lineno, "function": function, "python": code})
        if len(result) >= cap:
            break
    return result
