from app.contracts import Actor


async def test_internal_subtitle_artifact_is_stable_but_upload_remains_media_only(client, db, settings, seeded_user):
    from app.features.assets.service import save_bytes
    text = b'1\n00:00:00,000 --> 00:00:01,000\nsubtitle\n'
    result = await save_bytes(db, settings, Actor(seeded_user.id), 'subtitles.srt', text,
                              'application/x-subrip', 'local_subtitles')
    assert result['mime'] == 'application/x-subrip'
    assert (await client.get(f"/api/v1/assets/{result['id']}/content")).content == text
    external = await client.post('/api/v1/assets', files={'file': ('subtitles.srt', text, 'application/x-subrip')})
    assert external.status_code == 422
