import { format, formatDistanceToNow, parseISO } from 'date-fns';
import { Severity, AlertStatus, IncidentStatus, TaskStatus } from '@/types';

function formatDate(date: string | Date): string {
  const d = typeof date === 'string' ? parseISO(date) : date;
  return format(d, 'MMM dd, yyyy');
}

function formatDateTime(date: string | Date): string {
  const d = typeof date === 'string' ? parseISO(date) : date;
  return format(d, 'MMM dd, yyyy HH:mm');
}

function formatRelativeTime(date: string | Date): string {
  const d = typeof date === 'string' ? parseISO(date) : date;
  return formatDistanceToNow(d, { addSuffix: true });
}

function formatBytes(bytes: number): string {
  if (bytes === 0) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  const value = bytes / Math.pow(k, i);
  return `${value < 10 ? value.toFixed(1) : Math.round(value)} ${sizes[i]}`;
}

function formatPercentage(value: number): string {
  return `${Math.round(value * 10) / 10}%`;
}

function severityColor(severity: Severity): string {
  const colors: Record<Severity, string> = {
    critical: 'text-red-400',
    high: 'text-orange-400',
    medium: 'text-yellow-400',
    low: 'text-blue-400',
    info: 'text-green-400',
  };
  return colors[severity];
}

function severityBadgeColor(severity: Severity): string {
  const colors: Record<Severity, string> = {
    critical: 'bg-red-500/20 text-red-400 border border-red-500/30',
    high: 'bg-orange-500/20 text-orange-400 border border-orange-500/30',
    medium: 'bg-yellow-500/20 text-yellow-400 border border-yellow-500/30',
    low: 'bg-blue-500/20 text-blue-400 border border-blue-500/30',
    info: 'bg-green-500/20 text-green-400 border border-green-500/30',
  };
  return colors[severity];
}

function alertStatusColor(status: AlertStatus): string {
  const colors: Record<AlertStatus, string> = {
    new: 'bg-red-500/20 text-red-400 border border-red-500/30',
    acknowledged: 'bg-yellow-500/20 text-yellow-400 border border-yellow-500/30',
    investigating: 'bg-blue-500/20 text-blue-400 border border-blue-500/30',
    resolved: 'bg-green-500/20 text-green-400 border border-green-500/30',
    false_positive: 'bg-gray-500/20 text-gray-400 border border-gray-500/30',
  };
  return colors[status];
}

function incidentStatusColor(status: IncidentStatus): string {
  const colors: Record<IncidentStatus, string> = {
    open: 'bg-red-500/20 text-red-400 border border-red-500/30',
    in_progress: 'bg-blue-500/20 text-blue-400 border border-blue-500/30',
    contained: 'bg-yellow-500/20 text-yellow-400 border border-yellow-500/30',
    eradicated: 'bg-orange-500/20 text-orange-400 border border-orange-500/30',
    recovered: 'bg-green-500/20 text-green-400 border border-green-500/30',
    closed: 'bg-gray-500/20 text-gray-400 border border-gray-500/30',
  };
  return colors[status];
}

function taskStatusColor(status: TaskStatus): string {
  const colors: Record<TaskStatus, string> = {
    pending: 'bg-gray-500/20 text-gray-400 border border-gray-500/30',
    running: 'bg-blue-500/20 text-blue-400 border border-blue-500/30',
    completed: 'bg-green-500/20 text-green-400 border border-green-500/30',
    failed: 'bg-red-500/20 text-red-400 border border-red-500/30',
    cancelled: 'bg-gray-500/20 text-gray-400 border border-gray-500/30',
  };
  return colors[status];
}

export {
  formatDate,
  formatDateTime,
  formatRelativeTime,
  formatBytes,
  formatPercentage,
  severityColor,
  severityBadgeColor,
  alertStatusColor,
  incidentStatusColor,
  taskStatusColor,
};
