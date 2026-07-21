export type Severity = 'critical' | 'high' | 'medium' | 'low' | 'info';
export type AlertStatus = 'new' | 'investigating' | 'resolved' | 'false_positive';
export type IncidentStatus = 'open' | 'investigating' | 'contained' | 'eradicated' | 'recovered' | 'closed';
export type Priority = 'P1' | 'P2' | 'P3' | 'P4';
export type AssetType = 'workstation' | 'server' | 'router' | 'switch' | 'firewall' | 'printer' | 'iot' | 'other';
export type OSType = 'linux' | 'windows' | 'macos' | 'other';
export type PatchStatus = 'up_to_date' | 'pending' | 'outdated' | 'unknown';
export type AgentPlatform = 'linux' | 'windows';
export type AgentStatus = 'online' | 'offline' | 'error';
export type ReportType = 'daily' | 'weekly' | 'monthly' | 'incident' | 'custom';
export type ReportStatus = 'generating' | 'completed' | 'failed';

export interface User {
  id: string;
  username: string;
  email: string;
  role: 'admin' | 'analyst' | 'viewer';
}

export interface Note {
  id: string;
  author: string;
  content: string;
  created_at: string;
}

export interface IOC {
  type: string;
  value: string;
  context?: string;
}

export interface TimelineEvent {
  id: string;
  action: string;
  user: string;
  timestamp: string;
  details?: string;
}

export interface Alert {
  id: string;
  title: string;
  description: string;
  severity: Severity;
  status: AlertStatus;
  hostname: string;
  source_ip: string;
  destination_ip?: string;
  source: string;
  event_type?: string;
  username?: string;
  owner?: string;
  mitre_attack?: string[];
  iocs?: IOC[];
  notes?: Note[];
  related_events?: LogEvent[];
  created_at: string;
  updated_at: string;
}

export interface Incident {
  id: string;
  title: string;
  description: string;
  severity: Severity;
  status: IncidentStatus;
  priority: Priority;
  owner?: string;
  alert_ids: string[];
  alerts?: Alert[];
  evidence?: string[];
  notes?: Note[];
  timeline?: TimelineEvent[];
  resolution_notes?: string;
  alerts_count?: number;
  created_at: string;
  updated_at: string;
  closed_at?: string;
}

export interface Asset {
  id: string;
  hostname: string;
  ip_address: string;
  mac_address?: string;
  os_type: OSType;
  os_version?: string;
  asset_type: AssetType;
  owner?: string;
  department?: string;
  patch_status: PatchStatus;
  is_online: boolean;
  last_seen: string;
  agent_id?: string;
  agent?: Agent;
  recent_alerts?: Alert[];
  recent_events?: LogEvent[];
  metrics?: { cpu: number; ram: number; disk: number };
}

export interface AgentCommand {
  id: string;
  command: string;
  status: string;
  output?: string;
  executed_at: string;
}

export interface Agent {
  id: string;
  asset_id: string;
  asset?: Asset;
  hostname: string;
  platform: AgentPlatform;
  version: string;
  status: AgentStatus;
  cpu_usage: number;
  ram_usage: number;
  disk_usage: number;
  last_heartbeat: string;
  config?: Record<string, string>;
  command_history?: AgentCommand[];
  installed_at: string;
}

export interface LogEvent {
  id: string;
  timestamp: string;
  severity: Severity;
  source: string;
  event_type: string;
  description: string;
  hostname: string;
  username?: string;
  source_ip?: string;
  destination_ip?: string;
  raw_log?: string;
  metadata?: Record<string, string>;
}

export interface ReportContent {
  summary: {
    total_alerts: number;
    critical_alerts: number;
    resolved_alerts: number;
    total_incidents: number;
    resolved_incidents: number;
    total_assets: number;
    online_assets: number;
  };
  alert_breakdown: { severity: string; count: number }[];
  top_threats: string[];
  endpoint_health: { online: number; offline: number; error: number };
}

export interface Report {
  id: string;
  title: string;
  type: ReportType;
  period_start: string;
  period_end: string;
  created_by: string;
  status: ReportStatus;
  content?: ReportContent;
  created_at: string;
}

export interface DashboardStats {
  alerts_today: number;
  critical_alerts: number;
  agents_online: number;
  agents_total: number;
  open_incidents: number;
  failed_logins: number;
  blocked_threats: number;
  recent_alerts: Alert[];
  alerts_by_severity: { severity: string; count: number }[];
  events_timeline: { timestamp: string; count: number; severity: string }[];
  agent_status: { online: number; offline: number; error: number };
  top_assets: { hostname: string; alert_count: number }[];
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AlertStats {
  total: number;
  by_status: Record<AlertStatus, number>;
  by_severity: Record<Severity, number>;
}

export interface IncidentStats {
  total: number;
  by_status: Record<IncidentStatus, number>;
  by_severity: Record<Severity, number>;
}

export interface AssetStats {
  total: number;
  online: number;
  offline: number;
  by_type: Record<AssetType, number>;
}

export interface AgentStats {
  online: number;
  offline: number;
  error: number;
  by_platform: Record<AgentPlatform, number>;
}
