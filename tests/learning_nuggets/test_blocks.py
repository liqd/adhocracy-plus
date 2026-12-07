import pytest
from django.core.exceptions import ValidationError

from apps.learning_nuggets.blocks import LearningContentBlock


def test_learning_content_block_title_is_optional():
    title_block = LearningContentBlock().child_blocks["title"]

    assert not title_block.required


def test_extras_block_supports_video_embeds():
    extras_block = LearningContentBlock().child_blocks["extras"]
    embed_block = extras_block.child_blocks["embed"]

    assert embed_block.__class__.__name__ == "EmbedBlock"
    assert not embed_block.required


@pytest.mark.parametrize(
    "value",
    [
        {},
        {"title": "  "},
        {"description": "<p></p>"},
        {"description": "<p>&nbsp;</p>"},
        {"extras": []},
    ],
)
def test_learning_content_block_rejects_visually_empty_blocks(value):
    block = LearningContentBlock()

    with pytest.raises(ValidationError):
        block.clean(block.to_python(value))


def test_learning_content_block_accepts_a_description_only():
    block = LearningContentBlock()
    value = block.clean(block.to_python({"description": "<p>Text</p>"}))

    assert value["description"].source == "<p>Text</p>"


def test_learning_content_block_accepts_a_title_only():
    block = LearningContentBlock()
    value = block.clean(block.to_python({"title": "Erster Schritt"}))

    assert value["title"] == "Erster Schritt"
