from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import func, or_, select

from app.contracts import DomainError
from app.jobs.models import Reservation


def estimate(cfg, command, lane):
    if cfg.cloud_quota_unit != 'credits':
        raise DomainError(422, 'quota_unit', '当前套餐只按 Credits 记录，不支持混用其他计量单位')
    metrics = {'requests': 1 if lane == 'cloud' else 0, 'input_characters': len(str(command.params)),
               'max_output_tokens': 2000 if command.operation.startswith(('copy.', 'adapt.', 'vision.')) else None,
               'seconds': command.params.get('duration'), 'version': 'operator-reserve-v1',
               'basis': '人工预留额度，非账单预测；实际 Credits 需控制台核对' if lane == 'cloud' else '本地处理，无模型调用'}
    models = {'copy.generate': cfg.answer_model, 'copy.rewrite': cfg.answer_model,
              'vision.extract': cfg.vision_model, 'image.generate': cfg.image_model,
              'image.edit': cfg.image_edit_model, 'audio.tts': cfg.tts_model, 'audio.asr': cfg.asr_model,
              'video.generate': cfg.video_model, 'adapt.translate': cfg.answer_model}
    metrics['model'] = models.get(command.operation)
    amount = Decimal(str(cfg.cloud_credit_reserve_per_call)) if lane == 'cloud' else Decimal(0)
    if amount < 0 or (lane == 'cloud' and amount == 0):
        raise DomainError(422, 'invalid_reserve', '云调用需要正数预留额度')
    return amount, metrics


async def reserve(session, cfg, actor, job, amount):
    if job.lane == 'cloud':
        if not cfg.cloud_enabled:
            raise DomainError(403, 'cloud_disabled', '云端调用尚未开启；本地编辑与导出可继续使用')
        if not cfg.dashscope_api_key.get_secret_value():
            raise DomainError(503, 'key_missing', '阿里云模型密钥未配置')
        if amount <= 0 or amount > cfg.cloud_max_estimated_credits_per_job:
            raise DomainError(403, 'job_budget', '任务预留额度超过单任务上限，请检查本地配置')
        start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        used = await session.scalar(select(func.coalesce(func.sum(Reservation.amount), 0)).where(
            Reservation.unit == 'credits', Reservation.status != 'released',
            or_(Reservation.created_at >= start, Reservation.status == 'held')))
        if used + amount > cfg.cloud_daily_limit_credits:
            raise DomainError(403, 'daily_budget', '今日预留额度已达上限；请先核对已完成任务的实际用量')
    session.add(Reservation(job_id=job.id, owner_id=actor.user_id, amount=amount, unit='credits',
                             status='held' if job.lane == 'cloud' else 'settled', evidence={}))
