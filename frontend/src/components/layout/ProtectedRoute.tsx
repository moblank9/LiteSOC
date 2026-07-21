import { useContext } from 'react';
import { Navigate } from 'react-router-dom';
import { AuthContext } from '../../contexts/AuthContext';
import LoadingSpinner from '../common/LoadingSpinner';

interface ProtectedRouteProps {
  children: React.ReactNode;
  requiredRole?: string;
}

export default function ProtectedRoute({ children, requiredRole }: ProtectedRouteProps) {
  const auth = useContext(AuthContext);

  if (auth?.loading) {
    return <LoadingSpinner fullPage />;
  }

  if (!auth?.user) {
    return <Navigate to="/login" replace />;
  }

  if (requiredRole && auth.user.role !== requiredRole) {
    return <Navigate to="/dashboard" replace />;
  }

  return <>{children}</>;
}
