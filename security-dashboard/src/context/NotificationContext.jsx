import { createContext, useContext, useState, useEffect, useCallback, useRef } from 'react';
import { getApiBaseUrl } from '../lib/apiBaseUrl';

const NotificationContext = createContext(null);

const API_URL = getApiBaseUrl();
const POLL_INTERVAL_MS = 30_000; // refresh every 30 s
const READ_STORAGE_KEY = 'notif_read_ids';

// ── helpers ────────────────────────────────────────────────────────────────

const getAuthToken = () => localStorage.getItem('token');

const loadReadIds = () => {
  try {
    return new Set(JSON.parse(localStorage.getItem(READ_STORAGE_KEY) || '[]'));
  } catch {
    return new Set();
  }
};

const saveReadIds = (set) => {
  localStorage.setItem(READ_STORAGE_KEY, JSON.stringify([...set]));
};

/** Map a ScanJob + optional findings array → notification objects */
const buildNotificationsFromScans = (scans, readIds) => {
  const notifications = [];

  scans.forEach((scan) => {
    const scanId = scan.id;
    const target = scan.target || scan.scan_name || `Scan #${scanId}`;
    const finishedAt = scan.finished_at ? new Date(scan.finished_at) : null;
    const createdAt = scan.created_at ? new Date(scan.created_at) : null;
    const startedAt = scan.started_at ? new Date(scan.started_at) : null;

    const relativeTime = (date) => {
      if (!date) return 'recently';
      const diff = Date.now() - date.getTime();
      const mins = Math.floor(diff / 60_000);
      if (mins < 1) return 'just now';
      if (mins < 60) return `${mins} minute${mins > 1 ? 's' : ''} ago`;
      const hrs = Math.floor(mins / 60);
      if (hrs < 24) return `${hrs} hour${hrs > 1 ? 's' : ''} ago`;
      const days = Math.floor(hrs / 24);
      return `${days} day${days > 1 ? 's' : ''} ago`;
    };

    // Scan completed notification
    if (scan.status === 'completed') {
      const id = `scan_completed_${scanId}`;
      // Determine severity from scan_summary if present
      let severity = 'info';
      const summary = scan.scan_summary;
      if (summary) {
        if ((summary.critical || 0) > 0) severity = 'critical';
        else if ((summary.high || 0) > 0) severity = 'high';
        else if ((summary.medium || 0) > 0) severity = 'medium';
        else if ((summary.low || 0) > 0) severity = 'low';
      }
      notifications.push({
        id,
        type: 'scan_completed',
        severity,
        message: `Scan completed for "${target}"`,
        time: relativeTime(finishedAt),
        timestamp: finishedAt || createdAt,
        read: readIds.has(id),
        scanId,
      });
    }

    // Scan running / started notification
    if (scan.status === 'running') {
      const id = `scan_started_${scanId}`;
      notifications.push({
        id,
        type: 'scan_started',
        severity: 'medium',
        message: `Scan is running for "${target}" (${scan.progress ?? 0}% complete)`,
        time: relativeTime(startedAt),
        timestamp: startedAt || createdAt,
        read: readIds.has(id),
        scanId,
      });
    }

    // Scan failed notification
    if (scan.status === 'failed') {
      const id = `scan_failed_${scanId}`;
      notifications.push({
        id,
        type: 'scan_failed',
        severity: 'high',
        message: `Scan failed for "${target}"`,
        time: relativeTime(finishedAt || createdAt),
        timestamp: finishedAt || createdAt,
        read: readIds.has(id),
        scanId,
      });
    }

    // Critical / high vulnerability notifications from scan_summary
    const summary = scan.scan_summary;
    if (summary && scan.status === 'completed') {
      if ((summary.critical || 0) > 0) {
        const id = `vuln_critical_${scanId}`;
        notifications.push({
          id,
          type: 'vulnerability_found',
          severity: 'critical',
          message: `${summary.critical} critical vulnerabilit${summary.critical > 1 ? 'ies' : 'y'} found in "${target}"`,
          time: relativeTime(finishedAt),
          timestamp: finishedAt || createdAt,
          read: readIds.has(id),
          scanId,
        });
      } else if ((summary.high || 0) > 0) {
        const id = `vuln_high_${scanId}`;
        notifications.push({
          id,
          type: 'vulnerability_found',
          severity: 'high',
          message: `${summary.high} high-severity finding${summary.high > 1 ? 's' : ''} in "${target}"`,
          time: relativeTime(finishedAt),
          timestamp: finishedAt || createdAt,
          read: readIds.has(id),
          scanId,
        });
      }
    }
  });

  // Sort: newest first, unread before read
  notifications.sort((a, b) => {
    if (a.read !== b.read) return a.read ? 1 : -1;
    const ta = a.timestamp ? a.timestamp.getTime() : 0;
    const tb = b.timestamp ? b.timestamp.getTime() : 0;
    return tb - ta;
  });

  return notifications;
};

// ── Provider ───────────────────────────────────────────────────────────────

export const NotificationProvider = ({ children }) => {
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(false);
  const readIdsRef = useRef(loadReadIds());

  const rebuildNotifications = useCallback((scans) => {
    const built = buildNotificationsFromScans(scans, readIdsRef.current);
    setNotifications(built);
  }, []);

  const fetchScans = useCallback(async () => {
    const token = getAuthToken();
    if (!token) return;

    setLoading(true);
    try {
      const res = await fetch(
        `${API_URL}/scans?page=1&page_size=50&include_all=false`,
        { headers: { Authorization: `Bearer ${token}` } }
      );
      if (!res.ok) return;
      const data = await res.json();
      rebuildNotifications(data.items || []);
    } catch {
      // silently ignore — notifications are non-critical
    } finally {
      setLoading(false);
    }
  }, [rebuildNotifications]);

  // Initial fetch + polling
  useEffect(() => {
    fetchScans();
    const timer = setInterval(fetchScans, POLL_INTERVAL_MS);
    return () => clearInterval(timer);
  }, [fetchScans]);

  // ── Actions ──────────────────────────────────────────────────────────────

  const markAsRead = useCallback((id) => {
    readIdsRef.current.add(id);
    saveReadIds(readIdsRef.current);
    setNotifications((prev) =>
      prev.map((n) => (n.id === id ? { ...n, read: true } : n))
    );
  }, []);

  const markAllAsRead = useCallback(() => {
    setNotifications((prev) => {
      const updated = prev.map((n) => {
        readIdsRef.current.add(n.id);
        return { ...n, read: true };
      });
      saveReadIds(readIdsRef.current);
      return updated;
    });
  }, []);

  const unreadCount = notifications.filter((n) => !n.read).length;

  return (
    <NotificationContext.Provider
      value={{ notifications, unreadCount, markAsRead, markAllAsRead, loading, refresh: fetchScans }}
    >
      {children}
    </NotificationContext.Provider>
  );
};

export const useNotifications = () => useContext(NotificationContext);
