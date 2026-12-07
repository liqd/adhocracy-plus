import pytest
from django.core.exceptions import ValidationError

from apps.learning_nuggets.blocks import LearningContentBlock


def test_learning_content_block_title_is_optional():
    title_block = LearningContentBlock().child_blocks["title"]

    assert not title_block.required


def test_extras_block_supports_video_embeds():
    extras_block = LearningContentBlock().child_blocks["extras"]

    assert "embed" in extras_block.child_blocks


def test_learning_content_block_rejects_an_empty_block():
    with pytest.raises(ValidationError):
        LearningContentBlock().clean({})


def test_learning_content_block_accepts_a_description_only():
    block = LearningContentBlock()
    value = block.clean(block.to_python({"description": "<p>Text</p>"}))

    assert value["description"].source == "<p>Text</p>"
