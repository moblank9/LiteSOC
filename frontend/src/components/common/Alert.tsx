import { useEffect, useState } from 'react';
import { CheckCircle, XCircle, AlertTriangle, Info, X } from 'lucide-react';

interface AlertProps {
  type: 'success' | 'error' | 'warning' | 'info';
  message: string;
  onClose: () => void;
  autoClose?: boolean;
}

const typeConfig: Record<string, { bg: string; border: string; icon: React.ReactNode }> = {
  success: {
    bg: 'bg-green-500/10',
    border: 'border-green-500/30',
    icon: <CheckCircle size={18} className="text-green-400" />,
  },
  error: {
    bg: 'bg-red-500/10',
    border: 'border-red-500/30',
    icon: <XCircle size={18} className="text-red-400" />,
  },
  warning: {
    bg: 'bg-yellow-500/10',
    border: 'border-yellow-500/30',
    icon: <AlertTriangle size={18} className="text-yellow-400" />,
  },
  info: {
    bg: 'bg-blue-500/10',
    border: 'border-blue-500/30',
    icon: <Info size={18} className="text-blue-400" />,
  },
};

export default function AlertToast({ type, message, onClose, autoClose = true }: AlertProps) {
  const [visible, setVisible] = useState(false);
  const [exiting, setExiting] = useState(false);

  useEffect(() => {
    requestAnimationFrame(() => setVisible(true));
  }, []);

  useEffect(() => {
    if (!autoClose) return;
    const timer = setTimeout(() => {
      setExiting(true);
      setTimeout(onClose, 200);
    }, 5000);
    return () => clearTimeout(timer);
  }, [autoClose, onClose]);

  const handleClose = () => {
    setExiting(true);
    setTimeout(onClose, 200);
  };

  const config = typeConfig[type] ?? typeConfig.info;

  return (
    <div
      className={`flex items-start gap-3 w-80 px-4 py-3 rounded-xl border ${config.bg} ${config.border} shadow-lg shadow-black/30 transition-all duration-200 ${
        visible && !exiting ? 'translate-x-0 opacity-100' : 'translate-x-full opacity-0'
      }`}
    >
      <div className="flex-shrink-0 mt-0.5">{config.icon}</div>
      <p className="flex-1 text-sm text-gray-200">{message}</p>
      <button
        onClick={handleClose}
        className="flex-shrink-0 p-0.5 text-gray-500 hover:text-gray-300 transition-colors"
      >
        <X size={14} />
      </button>
    </div>
  );
}
