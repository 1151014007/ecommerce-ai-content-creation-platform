from dataclasses import dataclass

from app.contracts import DomainError


@dataclass(frozen=True)
class Capability:
    name: str
    title: str
    lane: str


CAPABILITIES = {c.name: c for c in [
    Capability('copy.generate', '商品文案与脚本', 'cloud'), Capability('copy.rewrite', '局部改写', 'cloud'),
    Capability('vision.extract', '识图提取资料', 'cloud'),
    Capability('image.generate', '场景图片', 'cloud'), Capability('image.edit', '参考与局部编辑', 'cloud'),
    Capability('image.cutout', '商品抠图', 'local'), Capability('image.compose', '商品套图', 'local'),
    Capability('layout.render', '详情与海报排版', 'local'),
    Capability('audio.tts', '语音配音', 'cloud'), Capability('audio.asr', '转写字幕', 'cloud'),
    Capability('audio.adjust', '语速调整', 'local'),
    Capability('video.generate', '图生视频镜头', 'cloud'), Capability('video.render', '时间线成片', 'local'),
    Capability('adapt.translate', '中英内容适配', 'cloud'), Capability('adapt.resize', '比例适配', 'local'),
]}
HANDLERS = {}
PREFLIGHTS = {}


def capability(name):
    if name not in CAPABILITIES:
        raise DomainError(422, 'unknown_capability', '不支持该创作能力')
    return CAPABILITIES[name]


def register(name):
    def decorate(fn):
        HANDLERS[name] = fn
        return fn
    return decorate


def preflight(name):
    def decorate(fn):
        PREFLIGHTS[name] = fn
        return fn
    return decorate
