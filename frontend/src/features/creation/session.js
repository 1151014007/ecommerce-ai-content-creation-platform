export function useCreationSession(workId = null) {
  let current = workId, text = '', generation = 0
  const sequences = new Map()
  return {
    switchTo(id) { current = id; text = ''; generation++; sequences.clear() },
    receive(event) {
      if (event.workId !== current || (sequences.get(event.jobId) || 0) >= event.seq) return false
      sequences.set(event.jobId, event.seq); if (event.text) text += event.text
      return true
    },
    currentText: () => text,
    token: () => generation,
    isCurrent: token => token === generation,
  }
}
