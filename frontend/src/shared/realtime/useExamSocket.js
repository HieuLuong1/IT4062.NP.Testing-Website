import { useCallback, useEffect, useRef, useState } from 'react';
import { makeMessage, ClientMessageType } from './protocol.js';

export function useExamSocket() {
  const socketRef = useRef(null);
  const [status, setStatus] = useState('disconnected');
  const [lastMessage, setLastMessage] = useState(null);

  const connect = useCallback(() => {
    if (socketRef.current && socketRef.current.readyState <= WebSocket.OPEN) return;
    const url = import.meta.env.VITE_EXAM_WS_URL || 'ws://localhost:8080/ws/exam';
    const socket = new WebSocket(url);
    socketRef.current = socket;
    setStatus('connecting');
    socket.onopen = () => {
      setStatus('connected');
      // TODO: lấy access token từ auth store và gửi AUTH trước khi gửi yêu cầu thi.
      socket.send(JSON.stringify(makeMessage(ClientMessageType.HEARTBEAT)));
    };
    socket.onmessage = (event) => {
      try { setLastMessage(JSON.parse(event.data)); }
      catch { setLastMessage({ type: 'UNPARSEABLE_MESSAGE' }); }
    };
    socket.onerror = () => setStatus('error');
    socket.onclose = () => setStatus('disconnected');
  }, []);

  const send = useCallback((type, payload = {}) => {
    const socket = socketRef.current;
    if (!socket || socket.readyState !== WebSocket.OPEN) return false;
    socket.send(JSON.stringify(makeMessage(type, payload)));
    return true;
  }, []);

  useEffect(() => () => socketRef.current?.close(), []);
  return { status, lastMessage, connect, send };
}
