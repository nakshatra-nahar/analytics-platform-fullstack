// src/app/components/sdk-stub.tsx
// SDK implementation that makes real API calls
// This connects the Next.js app to the FastAPI backend

'use client';

import { createContext, useContext, useState, useEffect, useCallback, ReactNode } from 'react';

// =============================================================================
// Types
// =============================================================================

export interface AnalyticsClientConfig {
  apiKey: string;
  baseUrl: string;
  onError?: (error: Error) => void;
}

export interface EventPayload {
  event_type: string;
  user_id: string;
  properties?: Record<string, unknown>;
  timestamp?: string;
}

export interface Event {
  event_id: string;
  org_id: string;
  user_id: string;
  event_type: string;
  properties: Record<string, unknown>;
  timestamp: string;
}

export interface EventFilters {
  user_id?: string;
  event_type?: string;
  start_date?: string;
  end_date?: string;
  limit?: number;
}

export interface MetricsParams {
  start_date: string;
  end_date: string;
  metrics?: string[];
}

export interface DailyMetrics {
  date: string;
  metrics: Record<string, number>;
}

export interface MetricsSummary {
  data: DailyMetrics[];
  totals: Record<string, number>;
}

interface EventsResponse {
  data: Event[];
  cursor: string | null;
  has_more: boolean;
}

// =============================================================================
// Context
// =============================================================================

interface AnalyticsContextValue {
  config: AnalyticsClientConfig;
}

const AnalyticsContext = createContext<AnalyticsContextValue | null>(null);

export function AnalyticsProvider({
  config,
  children
}: {
  config: AnalyticsClientConfig;
  children: ReactNode;
}) {
  return (
    <AnalyticsContext.Provider value={{ config }}>
      {children}
    </AnalyticsContext.Provider>
  );
}

function useAnalyticsConfig() {
  const context = useContext(AnalyticsContext);
  if (!context) {
    throw new Error('useAnalyticsConfig must be used within AnalyticsProvider');
  }
  return context.config;
}

// =============================================================================
// API Request Helper
// =============================================================================

async function apiRequest<T>(
  config: AnalyticsClientConfig,
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const url = `${config.baseUrl}${path}`;
  
  const response = await fetch(url, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${config.apiKey}`,
      ...options.headers,
    },
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(error.detail || `HTTP ${response.status}`);
  }

  return response.json();
}

// =============================================================================
// Hooks
// =============================================================================

export function useTrackEvent() {
  const config = useAnalyticsConfig();

  return useCallback(async (event: EventPayload) => {
    try {
      await apiRequest(config, '/api/v1/events', {
        method: 'POST',
        body: JSON.stringify({ events: [event] }),
      });
    } catch (error) {
      console.error('[Analytics] Track event failed:', error);
      config.onError?.(error as Error);
    }
  }, [config]);
}

interface UseEventsResult {
  events: Event[];
  loading: boolean;
  error: Error | null;
  hasMore: boolean;
  loadMore: () => void;
  refresh: () => void;
}

export function useEvents(filters: EventFilters): UseEventsResult {
  const config = useAnalyticsConfig();
  const [events, setEvents] = useState<Event[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const [hasMore, setHasMore] = useState(false);
  const [cursor, setCursor] = useState<string | null>(null);

  const fetchEvents = useCallback(async (existingEvents: Event[] = [], currentCursor: string | null = null) => {
    setLoading(true);
    setError(null);
    
    try {
      const params = new URLSearchParams();
      if (filters.user_id) params.set('user_id', filters.user_id);
      if (filters.event_type) params.set('event_type', filters.event_type);
      if (filters.start_date) params.set('start_date', filters.start_date);
      if (filters.end_date) params.set('end_date', filters.end_date);
      if (filters.limit) params.set('limit', filters.limit.toString());
      if (currentCursor) params.set('cursor', currentCursor);

      const response = await apiRequest<EventsResponse>(
        config,
        `/api/v1/events?${params.toString()}`
      );

      setEvents([...existingEvents, ...response.data]);
      setHasMore(response.has_more);
      setCursor(response.cursor);
    } catch (err) {
      setError(err instanceof Error ? err : new Error('Failed to load events'));
      config.onError?.(err as Error);
    } finally {
      setLoading(false);
    }
  }, [config, filters.user_id, filters.event_type, filters.start_date, filters.end_date, filters.limit]);

  const loadMore = useCallback(() => {
    if (!loading && hasMore && cursor) {
      fetchEvents(events, cursor);
    }
  }, [loading, hasMore, cursor, events, fetchEvents]);

  const refresh = useCallback(() => {
    setEvents([]);
    setCursor(null);
    fetchEvents([], null);
  }, [fetchEvents]);

  // Initial load
  useEffect(() => {
    setEvents([]);
    setCursor(null);
    fetchEvents([], null);
  }, [filters.user_id, filters.event_type, filters.start_date, filters.end_date, filters.limit]);

  return {
    events,
    loading,
    error,
    hasMore,
    loadMore,
    refresh,
  };
}

interface UseMetricsResult {
  data: MetricsSummary | null;
  loading: boolean;
  error: Error | null;
  refresh: () => void;
}

export function useMetrics(params: MetricsParams): UseMetricsResult {
  const config = useAnalyticsConfig();
  const [data, setData] = useState<MetricsSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);

  const fetchMetrics = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      const queryParams = new URLSearchParams({
        start_date: params.start_date,
        end_date: params.end_date,
      });

      if (params.metrics) {
        params.metrics.forEach(m => queryParams.append('metrics', m));
      }

      const response = await apiRequest<MetricsSummary>(
        config,
        `/api/v1/metrics/summary?${queryParams.toString()}`
      );

      setData(response);
    } catch (err) {
      setError(err instanceof Error ? err : new Error('Failed to load metrics'));
      config.onError?.(err as Error);
    } finally {
      setLoading(false);
    }
  }, [config, params.start_date, params.end_date, params.metrics]);

  useEffect(() => {
    fetchMetrics();
  }, [params.start_date, params.end_date, JSON.stringify(params.metrics)]);

  return {
    data,
    loading,
    error,
    refresh: fetchMetrics,
  };
}
