from PIL import Image


def test_partial_edit_preserves_outside_and_really_changes_inside():
    from app.features.images.compositor import paste_region
    original = Image.new('RGBA', (120, 90), '#deccbb')
    generated = Image.new('RGBA', original.size, '#abcdef')
    result = paste_region(original, generated, (20, 10, 70, 50))
    assert result.getpixel((25, 25)) == generated.getpixel((25, 25))
    for x in range(original.width):
        for y in range(original.height):
            if not (20 <= x < 70 and 10 <= y < 50):
                assert result.getpixel((x, y)) == original.getpixel((x, y))
