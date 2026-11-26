import hashlib
import re

from app.contracts import DomainError

NUMBER = r'(?:CNY|USD|¥|￥|\$)?\s*[-+]?\d+(?:\.\d+)?\s*(?:ml|mL|kg|cm|mm|g|L|%|元|毫升|厘米|毫米|千克|克|升|℃|°C)?'


def protect(text, values=()):
    phrases = [re.escape(v) for v in sorted(set(values), key=len, reverse=True) if v and len(v) >= 2]
    pattern = re.compile('|'.join(phrases + [NUMBER]), re.I)
    prefix = hashlib.sha256(text.encode()).hexdigest()[:8]
    mapping = {}

    def replace(match):
        token = f'__KEEP_{prefix}_{len(mapping)}__'
        mapping[token] = match.group(0)
        return token
    return pattern.sub(replace, text), mapping


def restore(text, mapping):
    if any(text.count(token) != 1 for token in mapping):
        raise DomainError(422, 'protected_value_changed', '翻译未完整保留受保护参数，请检查后重新选择文本')
    remaining = text
    for token in mapping:
        remaining = remaining.replace(token, '')
    if re.search(r'\d|__KEEP_', remaining):
        raise DomainError(422, 'new_numeric_claim', '翻译新增了数字或参数，结果未采用')
    for token, original in mapping.items():
        text = text.replace(token, original)
    return text
