import { getToken } from './api';
import { WSMessage } from '@/types';

type MessageHandler = (data: unknown) => void;

let ws: WebSocket | null = null;
let reconnectAttempts = 0;
let reconnectTimeout: ReturnType<typeof setTimeout> | null = null;
let pingInterval: ReturnType<typeof setInterval> | null = null;
let pongReceived = true;

const handlers: Record<string, MessageHandler[]> = {
  alert: [],
  event: [],
  agent_status: [],
};

function connectWS(token: string): WebSocket {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const wsUrl = `${protocol}//${window.location.host}/ws?token=${token}`;

  ws = new WebSocket(wsUrl);

  ws.onopen = () => {
    reconnectAttempts = 0;
    pongReceived = true;

    pingInterval = setInterval(() => {
      if (!pongReceived) {
        ws?.close();
        return;
      }
      pongReceived = false;
      ws?.send(JSON.stringify({ type: 'ping', timestamp: new Date().toISOString() }));
    }, 30000);
  };

  ws.onmessage = (event) => {
    try {
      const message: WSMessage = JSON.parse(event.data);

      if (message.type === 'pong') {
        pongReceived = true;
        return;
      }

      const typeHandlers = handlers[message.type];
      if (typeHandlers) {
        typeHandlers.forEach((handler) => handler(message.data));
      }
    } catch {
      // Ignore malformed messages
    }
  };

  ws.onclose = () => {
    if (pingInterval) {
      clearInterval(pingInterval);
      pingInterval = null;
    }

    const delay = Math.min(1000 * Math.pow(2, reconnectAttempts), 30000);
    reconnectAttempts++;

    reconnectTimeout = setTimeout(() => {
      const currentToken = getToken();
      if (currentToken) {
        connectWS(currentToken);
      }
    }, delay);
  };

  ws.onerror = () => {
    ws?.close();
  };

  return ws;
}

function onAlert(callback: MessageHandler): () => void {
  handlers.alert.push(callback);
  return () => {
    handlers.alert = handlers.alert.filter((h) => h !== callback);
  };
}

function onEvent(callback: MessageHandler): () => void {
  handlers.event.push(callback);
  return () => {
    handlers.event = handlers.event.filter((h) => h !== callback);
  };
}

function onAgentStatus(callback: MessageHandler): () => void {
  handlers.agent_status.push(callback);
  return () => {
    handlers.agent_status = handlers.agent_status.filter((h) => h !== callback);
  };
}

function disconnectWS(): void {
  if (reconnectTimeout) {
    clearTimeout(reconnectTimeout);
    reconnectTimeout = null;
  }
  if (pingInterval) {
    clearInterval(pingInterval);
    pingInterval = null;
  }
  if (ws) {
    ws.close();
    ws = null;
  }
  reconnectAttempts = 0;
}

export { connectWS, disconnectWS, onAlert, onEvent, onAgentStatus };
