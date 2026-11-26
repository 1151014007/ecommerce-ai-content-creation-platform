import { describe, it, expect } from 'vitest'
import { useCreationSession } from './session'
describe('creation subscription ownership', () => {
  it('ignores old work chunks and duplicate events', () => {
    const session = useCreationSession('A')
    session.receive({ workId: 'A', jobId: 'one', seq: 1, text: 'first' })
    session.switchTo('B')
    session.receive({ workId: 'A', jobId: 'one', seq: 2, text: 'old' })
    expect(session.currentText()).toBe('')
    session.receive({ workId: 'B', jobId: 'two', seq: 1, text: 'new' })
    session.receive({ workId: 'B', jobId: 'two', seq: 1, text: 'duplicate' })
    expect(session.currentText()).toBe('new')
  })
})
