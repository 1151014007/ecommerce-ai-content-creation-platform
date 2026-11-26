from app.jobs.models import JobEvent


def emit(session, job, kind, data=None):
    job.seq += 1
    session.add(JobEvent(job_id=job.id, seq=job.seq, type=kind,
                         data={'status': job.status, **(data or {})}))


def event_view(e):
    return {'job_id': str(e.job_id), 'seq': e.seq, 'type': e.type, 'data': e.data}
