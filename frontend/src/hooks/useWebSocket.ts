import { useEffect, useState, useRef, useCallback } from 'react';
import { connectWS, disconnectWS, onAlert, onEvent, onAgentStatus } from '@/utils/websocket';
import { getToken } from '@/utils/api';
import { SecurityEvent, Alert, Agent } from '@/types';

interface UseWebSocketReturn {
  alerts: Alert[];
  events: SecurityEvent[];
  agentStatuses: Agent[];
  isConnected: boolean;
}

export function useWebSocket(): UseWebSocketReturn {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [events, setEvents] = useState<SecurityEvent[]>([]);
  const [agentStatuses, setAgentStatuses] = useState<Agent[]>([]);
  const [isConnected, setIsConnected] = useState(false);
  const mountedRef = useRef(true);

  const handleAlert = useCallback((data: unknown) => {
    if (!mountedRef.current) return;
    const alert = data as Alert;
    setAlerts((prev) => [alert, ...prev].slice(0, 100));
  }, []);

  const handleEvent = useCallback((data: unknown) => {
    if (!mountedRef.current) return;
    const event = data as SecurityEvent;
    setEvents((prev) => [event, ...prev].slice(0, 100));
  }, []);

  const handleAgentStatus = useCallback((data: unknown) => {
    if (!mountedRef.current) return;
    const agent = data as Agent;
    setAgentStatuses((prev) => {
      const idx = prev.findIndex((a) => a.id === agent.id);
      if (idx >= 0) {
        const updated = [...prev];
        updated[idx] = agent;
        return updated;
      }
      return [agent, ...prev].slice(0, 50);
    });
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    const token = getToken();
    if (!token) return;

    connectWS(token);
    setIsConnected(true);

    const unsubAlert = onAlert(handleAlert);
    const unsubEvent = onEvent(handleEvent);
    const unsubAgent = onAgentStatus(handleAgentStatus);

    return () => {
      mountedRef.current = false;
      unsubAlert();
      unsubEvent();
      unsubAgent();
      disconnectWS();
      setIsConnected(false);
    };
  }, [handleAlert, handleEvent, handleAgentStatus]);

  return { alerts, events, agentStatuses, isConnected };
}
