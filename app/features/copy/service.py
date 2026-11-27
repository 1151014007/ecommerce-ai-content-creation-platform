import json
import re
from copy import deepcopy
from uuid import uuid4

from pydantic import ValidationError

from app.contracts import DomainError
from app.features.copy.prompts import messages
from app.features.copy.schemas import CopyOutput, CopyParams
from app.graph.commerce import create_graph
from app.jobs.handlers import register
from app.providers.aliyun.text import AliyunProvider
from app.providers.contracts import ProviderError


def get_provider(cfg):
    return AliyunProvider(cfg)


def grounding_issues(blocks, facts):
    allowed = {f['id']: f['value'] for f in facts}
    claim_pattern = r'(?<![\d.])[-+]?\d+(?:\.\d+)?\s*(?:ml|L|cm|mm|kg|g|℃|°C|%|元|小时|分钟|毫升|升|克)(?![a-zA-Z])'
    def normalize(value):
        return re.sub(r'\s+', '', value).lower()
    fact_claims = {normalize(c) for value in allowed.values() for c in re.findall(claim_pattern, value, re.I)}
    issues = []
    for block in blocks:
        for ref in block.get('fact_refs', []):
            if ref not in allowed:
                issues.append(f"文本块引用了未确认参数：{ref}")
        claims = re.findall(claim_pattern, block['text'], re.I)
        for claim in claims:
            if normalize(claim) not in fact_claims:
                issues.append(f'请核实无来源参数：{claim}')
        if re.search(r'全网第一|国家级|百分之百|绝对安全|根治|零风险', block['text']):
            issues.append('请检查绝对化或功效宣传')
    return list(dict.fromkeys(issues))


def parse_output(response):
    try:
        text = response['choices'][0]['message']['content'].strip()
        if text.startswith('```'):
            text = re.sub(r'^```(?:json)?\s*|\s*```$', '', text)
        return CopyOutput.model_validate(json.loads(text))
    except (KeyError, IndexError, AttributeError, ValueError, ValidationError):
        raise ProviderError('模型未返回可编辑的结构化文案；结果已记录，不会自动再次调用') from None


@register('copy.generate')
@register('copy.rewrite')
async def generate(ctx, command, snapshot):
    if not snapshot.get('card'):
        raise DomainError(422, 'product_required', '请先选择商品资料卡')
    params = CopyParams.model_validate(command.params)
    old = snapshot.get('document') or {}
    target = None
    if command.operation == 'copy.rewrite':
        target = next((b for b in old.get('blocks', []) if b['id'] == params.block_id), None)
        if target is None:
            raise DomainError(404, 'block_missing', '需要改写的文本块不存在')
    provider = get_provider(ctx.cfg)
    try:
        async def infer(prompt):
            return await ctx.external('copy', lambda: provider.text(prompt))

        def validate(response):
            result = parse_output(response)
            blocks = [b.model_dump() | {'id': uuid4().hex} for b in result.blocks]
            if target:
                if len(blocks) != 1:
                    raise ProviderError('局部改写返回多个文本块；请检查任务结果')
                blocks[0]['id'] = target['id']
                blocks = [blocks[0] if b['id'] == target['id'] else deepcopy(b) for b in old['blocks']]
            issues = grounding_issues(blocks, snapshot['confirmed_facts'])
            return {'document': {'kind': old.get('kind', params.kind) if target else params.kind,
                'language': params.language, 'blocks': blocks, 'grounding_issues': issues,
                'review_status': 'needs_review', 'brief': params.model_dump()}, 'asset_ids': [],
                'usage': response.get('usage') or {'basis': 'unknown'}}
        return await create_graph(messages(params, snapshot, target), infer, validate)
    finally:
        await provider.close()


def markdown(document):
    lines = []
    for b in document.get('blocks', []):
        prefix = '## ' if b.get('type') == 'heading' else '- ' if b.get('type') == 'bullet' else ''
        lines.append(prefix + b['text'])
    return '\n\n'.join(lines) + '\n'
