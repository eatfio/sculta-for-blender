import pytest

from sculta_blender.modeling.templates import TEMPLATES, design_parts
from sculta_blender.modeling.units import gltf_to_blender


@pytest.mark.parametrize("kind", TEMPLATES)
def test_templates_expose_unique_and_stable_parts(kind):
    template = TEMPLATES[kind]
    values = template.defaults()
    code, parts = template.generate(values)
    ids = {part.id for part in parts}
    assert ids and len(ids) == len(parts)
    assert all(f"{part.id} = " in code for part in parts)
    assert ids == {part.id for part in template.generate({**values, "width": values["width"] + 20})[1]}
    assert design_parts(kind, values)["status"] == "Design reference"


@pytest.mark.parametrize("bad", [True, float("nan"), -1, 20001, "1000"])
def test_invalid_width(bad):
    template = TEMPLATES["BOX"]
    with pytest.raises(ValueError):
        template.generate({**template.defaults(), "width": bad})


def test_invalid_template_dependencies():
    template = TEMPLATES["CABINET"]
    with pytest.raises(ValueError):
        template.generate({**template.defaults(), "height": 60, "count": 20})


def test_axes_and_units():
    assert gltf_to_blender((1.0, 0.75, -0.5)) == (1, 0.5, 0.75)
    assert gltf_to_blender((1.0, 0.75, -0.5), 0.01) == (100, 50, 75)


def test_ai_interface_only_uses_validated_template_parameters():
    from sculta_blender.ai.provider import validate_proposal

    draft = validate_proposal('{"template":"TABLE","parameters":{"width":1800}}')
    assert "Top = box(1800,900,32" in draft.preview()
    with pytest.raises(ValueError):
        validate_proposal('{"template":"TABLE","parameters":{"shell":"command"}}')
    with pytest.raises(ValueError):
        validate_proposal('{"template":"TABLE","parameters":{"leg":true}}')
