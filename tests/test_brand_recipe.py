from app.features.copy.prompts import messages
from app.features.copy.schemas import CopyParams


def test_author_brand_preferences_reach_grounded_copy_prompt():
    snapshot = {'card': {'product_name': '随行杯', 'facts': []}, 'confirmed_facts': [],
        'brand_recipe': {'tone': '清楚、克制', 'accent_color': '#556677', 'font_reference': 'workspace_chinese'}}
    prompt = messages(CopyParams(), snapshot)
    import json
    assert json.loads(prompt[1]['content'])['brand_recipe'] == snapshot['brand_recipe']
