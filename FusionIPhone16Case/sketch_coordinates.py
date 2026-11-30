"""Exact symbolic identities for the affine coordinate expressions used by the case.

Keys use rational arithmetic, never rounded evaluated coordinates. Two user
parameters with the same current value must remain independent after an edit.
"""
import ast
from fractions import Fraction
import re


def coordinate_key(expression):
    # The builder generates coordinates in mm. Dimensional validity is checked by
    # Fusion separately; here mm literals are normalized for symbolic comparison.
    source = re.sub(r'(?<=\d)\s*mm\b', '', expression).strip()
    tree = ast.parse(source, mode='eval')

    def combine(a, b, sign=1):
        result = dict(a)
        for name, value in b.items():
            result[name] = result.get(name, Fraction(0)) + sign*value
        return {name: value for name, value in result.items() if value}

    def scale(a, factor):
        return {name: value*factor for name, value in a.items() if value*factor}

    def constant(a):
        return not (set(a)-{''})

    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = Fraction(ast.get_source_segment(source, node))
            return {'': value} if value else {}
        if isinstance(node, ast.Name):
            return {node.id: Fraction(1)}
        if isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.UAdd):
                return visit(node.operand)
            if isinstance(node.op, ast.USub):
                return scale(visit(node.operand), -1)
        if isinstance(node, ast.BinOp):
            a, b = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add):
                return combine(a, b)
            if isinstance(node.op, ast.Sub):
                return combine(a, b, -1)
            if isinstance(node.op, ast.Mult):
                if constant(a):
                    return scale(b, a.get('', Fraction(0)))
                if constant(b):
                    return scale(a, b.get('', Fraction(0)))
            if isinstance(node.op, ast.Div) and constant(b):
                return scale(a, 1/b.get('', Fraction(0)))
        raise ValueError('Unsupported non-affine coordinate expression: '+expression)

    return tuple(sorted(visit(tree.body).items()))
