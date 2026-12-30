import ast
import importlib.util
import re
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
WEB = ROOT / "web"
SHARED = WEB / "comfy_shared.js"
WIDGETS = WEB / "widgets.js"


def _js(path):
    return re.sub(r"/\*.*?\*/|(?<![:'\"\\])//[^\n]*", "", path.read_text(), flags=re.S)


def _shared_declarations():
    source = _js(SHARED)
    starts = list(re.finditer(r"^(export\s+)?(?:async\s+)?(?:function|const|let|class)\s+(\w+)", source, re.M))
    ends = [m.start() for m in starts[1:]] + [len(source)]
    bodies = {m[2]: source[m.end() : end] for m, end in zip(starts, ends)}
    exported = {m[2] for m in starts if m[1]}
    return bodies, exported


def _names_imported_from_shared(path):
    source = _js(path)
    names = set()
    for clause in re.findall(r"import\s+([^'\"]+?)\s+from\s+['\"][^'\"]*comfy_shared\.js['\"]", source):
        namespace = re.match(r"\*\s+as\s+(\w+)", clause)
        if namespace:
            names |= set(re.findall(rf"\b{namespace[1]}\.(\w+)", source))
        else:
            names |= {part.split()[0] for part in clause.strip("{} \n").split(",") if part.strip()}
    return names


@pytest.fixture
def color_nodes(monkeypatch):
    pil = types.ModuleType("PIL")
    pil.Image = pil.ImageOps = pil.ImageChops = types.SimpleNamespace(Image=object)
    for name, stub in (("torch", types.ModuleType("torch")), ("numpy", types.ModuleType("numpy")), ("PIL", pil)):
        monkeypatch.setitem(sys.modules, name, stub)
    spec = importlib.util.spec_from_file_location("color_nodes_under_test", ROOT / "color_nodes.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_node_class_is_registered():
    tree = ast.parse((ROOT / "color_nodes.py").read_text())
    node_classes = {
        cls.name
        for cls in tree.body
        if isinstance(cls, ast.ClassDef)
        and any(
            isinstance(statement, ast.Assign) and any(getattr(t, "id", None) == "FUNCTION" for t in statement.targets)
            for statement in cls.body
        )
    }
    mapping = next(
        statement.value
        for statement in tree.body
        if isinstance(statement, ast.Assign)
        and any(getattr(t, "id", None) == "NODE_CLASS_MAPPINGS" for t in statement.targets)
    )
    assert node_classes - {value.id for value in mapping.values} == set()


def test_every_shared_export_is_reachable_from_another_web_file():
    bodies, exported = _shared_declarations()
    pending = [name for path in WEB.rglob("*.js") if path != SHARED for name in _names_imported_from_shared(path)]
    reached = set()
    while pending:
        name = pending.pop()
        if name in bodies and name not in reached:
            reached.add(name)
            pending += [other for other in bodies if re.search(rf"(?<![.\w]){other}\b", bodies[name])]
    assert exported - reached == set()


def test_shared_module_does_not_call_an_undefined_log():
    source = _js(SHARED)
    if re.search(r"(?<![.\w])log\s*\(", source):
        assert re.search(r"\b(function|const|let|var)\s+log\b|import[^;\n]*\blog\b[^;\n]*from", source)


def test_widgets_has_no_never_filled_to_widget_list():
    assert not re.search(r"\b(let|const|var)\s+toWidget\b", _js(WIDGETS))


def test_hex_to_rgb_is_registered(color_nodes):
    assert color_nodes.NODE_CLASS_MAPPINGS.get("Hex to RGB") is color_nodes.HexToRGB


def test_hex_to_rgb_converts_through_its_declared_input(color_nodes):
    node_class = color_nodes.NODE_CLASS_MAPPINGS["Hex to RGB"]
    (input_name,) = node_class.INPUT_TYPES()["required"]
    assert input_name == "hex_string"
    assert getattr(node_class(), node_class.FUNCTION)(**{input_name: "#ff8000"}) == (255, 128, 0)


def test_existing_nodes_stay_registered(color_nodes):
    assert {"Color Picker", "Color to RGB", "Color to Hex", "Image Replace Color", "Invert Color"} <= set(
        color_nodes.NODE_CLASS_MAPPINGS
    )


def test_every_shared_name_used_by_widgets_is_exported():
    used = _names_imported_from_shared(WIDGETS)
    assert used
    assert used - _shared_declarations()[1] == set()
