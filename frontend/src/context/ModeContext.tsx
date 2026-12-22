import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { api } from '../api/client';
import type { ExecutionMode, SystemHealth } from '../types/api';

interface ModeContextValue {
  mode: ExecutionMode;
  setMode: (mode: ExecutionMode) => void;
  health: SystemHealth | null;
  refreshHealth: () => Promise<void>;
}

const ModeContext = createContext<ModeContextValue | undefined>(undefined);

export function ModeProvider({ children }: { children: ReactNode }) {
  const [mode, setMode] = useState<ExecutionMode>('mock');
  const [health, setHealth] = useState<SystemHealth | null>(null);

  const refreshHealth = async () => {
    try {
      const data = await api.getHealth();
      setHealth(data);
    } catch {
      // Backend might be restarting; pages show clear inline status
    }
  };

  useEffect(() => {
    void refreshHealth();
  }, []);

  return (
    <ModeContext.Provider value={{ mode, setMode, health, refreshHealth }}>
      {children}
    </ModeContext.Provider>
  );
}

export function useAppMode() {
  const ctx = useContext(ModeContext);
  if (!ctx) throw new Error('useAppMode must be used within ModeProvider');
  return ctx;
}
