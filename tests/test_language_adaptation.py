import json
from types import SimpleNamespace

import pytest

from app.contracts import CapabilityCommand, DomainError


def test_protected_values_survive_and_missing_markers_are_rejected():
    from app.features.adapt.protected_values import protect, restore
    text, mapping = protect('MORI A-350 容量350ml，价格99元', ['MORI', 'A-350'])
    assert '350ml' not in text and '99元' not in text
    assert restore(text.replace('容量', 'Capacity').replace('价格', 'Price'), mapping) == 'MORI A-350 Capacity350ml，Price99元'
    with pytest.raises(DomainError):
        restore('Capacity500ml, Price$99', mapping)


async def test_translation_is_editable_and_preserves_fact_refs(monkeypatch):
    from app.features.adapt.service import translate
    class Provider:
        async def text(self, messages):
            body = json.loads(messages[-1]['content'])
            return {'choices': [{'message': {'content': json.dumps({'fields': {f['id']: f['text'].replace('容量', 'Capacity') for f in body['fields']}})}}], 'usage': {'output_tokens': 10}}
        async def close(self):
            pass
    monkeypatch.setattr('app.features.adapt.service.get_provider', lambda cfg: Provider())
    class Context:
        cfg = SimpleNamespace()
        async def external(self, key, action):
            return await action()
    snapshot = {'card': {'sku': 'A-350', 'brand': 'MORI'}, 'document': {'kind': 'selling_points', 'language': 'zh-CN',
        'blocks': [{'id': 'a', 'type': 'paragraph', 'text': '容量350ml', 'fact_refs': ['capacity']}]}}
    c = CapabilityCommand(operation='adapt.translate', work_id='00000000-0000-0000-0000-000000000001',
        base_revision_id='00000000-0000-0000-0000-000000000002', params={'language': 'en'})
    result = await translate(Context(), c, snapshot)
    assert result['document']['language'] == 'en'
    assert result['document']['blocks'][0]['text'] == 'Capacity350ml'
    assert result['document']['blocks'][0]['fact_refs'] == ['capacity']
    assert snapshot['document']['blocks'][0]['text'] == '容量350ml'


def test_translated_audio_requires_new_voice_timing():
    from app.features.adapt.service import invalidate_audio
    doc = {'audio_asset_id': 'old', 'duration_ms': 3000, 'cues': [
        {'id': 'a', 'start_ms': 0, 'end_ms': 3000, 'text': 'new words', 'timing_source': 'word'}]}
    invalidate_audio(doc)
    assert doc['audio_asset_id'] is None and doc['needs_revoice']
    assert doc['cues'][0]['timing_source'] == 'manual'
