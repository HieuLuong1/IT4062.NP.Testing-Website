export const ClientMessageType = Object.freeze({
  AUTH: 'AUTH', START_ATTEMPT: 'START_ATTEMPT', ANSWER_UPDATE: 'ANSWER_UPDATE',
  SUBMIT_ATTEMPT: 'SUBMIT_ATTEMPT', VIOLATION: 'VIOLATION', HEARTBEAT: 'HEARTBEAT',
  RESUME_ATTEMPT: 'RESUME_ATTEMPT',
});
export function makeMessage(type, payload = {}, token = undefined) {
  return { version: 1, requestId: crypto.randomUUID(), type, ...(token ? { token } : {}), payload };
}
