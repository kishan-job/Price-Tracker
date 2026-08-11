import { createContext, useContext, ReactNode } from 'react';
import { useConfig, useHealth } from '../hooks';
import type { AppConfig, Health, PipelineMode } from '../lib/types';

interface MonitorApi {
  /** Most recent health payload (may be undefined while loading). */
  health?: Health;
  healthLoading: boolean;
  healthError: boolean;
  running: boolean;
  paused: boolean;
  /** Full app config (cached by TanStack Query). */
  config?: AppConfig;
  configLoading: boolean;
  /** Current pipeline mode. */
  mode: PipelineMode | string;
  buyable: boolean;
  refetch: () => void;
}

const MonitorContext = createContext<MonitorApi | null>(null);

export function MonitorProvider({ children }: { children: ReactNode }) {
  const health = useHealth();
  const config = useConfig();

  const mode: PipelineMode | string = config.data?.pipeline?.mode ?? 'unknown';
  const buyable = mode === 'MANUAL_APPROVE' || mode === 'AUTO_BUY';

  const api: MonitorApi = {
    health: health.data,
    healthLoading: health.isLoading,
    healthError: health.isError,
    running: health.data?.monitor_running ?? false,
    paused: health.data?.monitor_paused ?? false,
    config: config.data,
    configLoading: config.isLoading,
    mode,
    buyable,
    refetch: health.refetch,
  };

  return <MonitorContext.Provider value={api}>{children}</MonitorContext.Provider>;
}

export function useMonitor(): MonitorApi {
  const ctx = useContext(MonitorContext);
  if (!ctx) throw new Error('useMonitor must be used within MonitorProvider');
  return ctx;
}
