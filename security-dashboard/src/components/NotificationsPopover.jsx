import { Bell, RefreshCw } from 'lucide-react';
import { Button } from './ui/button';
import { Popover, PopoverContent, PopoverTrigger } from './ui/popover';
import { ScrollArea } from './ui/scroll-area';
import { useNotifications } from '../context/NotificationContext';

const SEVERITY_META = {
  critical: {
    label: 'Critical',
    iconBg: 'bg-red-100',
    iconText: 'text-red-600',
    badge: 'bg-red-100 text-red-700 border-red-200',
    unreadBg: 'bg-red-50',
    border: 'border-red-300',
  },
  high: {
    label: 'High',
    iconBg: 'bg-orange-100',
    iconText: 'text-orange-600',
    badge: 'bg-orange-100 text-orange-700 border-orange-200',
    unreadBg: 'bg-orange-50',
    border: 'border-orange-300',
  },
  medium: {
    label: 'Medium',
    iconBg: 'bg-yellow-100',
    iconText: 'text-yellow-700',
    badge: 'bg-yellow-100 text-yellow-700 border-yellow-200',
    unreadBg: 'bg-yellow-50',
    border: 'border-yellow-300',
  },
  low: {
    label: 'Low',
    iconBg: 'bg-green-100',
    iconText: 'text-green-600',
    badge: 'bg-green-100 text-green-700 border-green-200',
    unreadBg: 'bg-green-50',
    border: 'border-green-300',
  },
  info: {
    label: 'Info',
    iconBg: 'bg-blue-100',
    iconText: 'text-blue-600',
    badge: 'bg-blue-100 text-blue-700 border-blue-200',
    unreadBg: 'bg-blue-50',
    border: 'border-blue-300',
  },
};

const resolveSeverity = (notification) => {
  const rawSeverity = String(notification?.severity || '').trim().toLowerCase();
  if (SEVERITY_META[rawSeverity]) return rawSeverity;
  if (notification?.type === 'vulnerability_found') return 'critical';
  return 'info';
};

const NotificationIcon = ({ type, severity }) => {
  const meta = SEVERITY_META[severity] || SEVERITY_META.info;
  const cls = `h-4 w-4 ${meta.iconText}`;

  const icons = {
    scan_completed: (
      <svg xmlns="http://www.w3.org/2000/svg" className={cls} viewBox="0 0 20 20" fill="currentColor">
        <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
      </svg>
    ),
    scan_started: (
      <svg xmlns="http://www.w3.org/2000/svg" className={cls} viewBox="0 0 20 20" fill="currentColor">
        <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm1-12a1 1 0 10-2 0v4a1 1 0 00.293.707l2.828 2.829a1 1 0 101.415-1.415L11 9.586V6z" clipRule="evenodd" />
      </svg>
    ),
    scan_failed: (
      <svg xmlns="http://www.w3.org/2000/svg" className={cls} viewBox="0 0 20 20" fill="currentColor">
        <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clipRule="evenodd" />
      </svg>
    ),
    vulnerability_found: (
      <svg xmlns="http://www.w3.org/2000/svg" className={cls} viewBox="0 0 20 20" fill="currentColor">
        <path fillRule="evenodd" d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z" clipRule="evenodd" />
      </svg>
    ),
  };

  return (
    <div className={`rounded-full p-2 ${meta.iconBg} flex-shrink-0`}>
      {icons[type] || icons.scan_completed}
    </div>
  );
};

const NotificationsPopover = () => {
  const { notifications, unreadCount, markAsRead, markAllAsRead, loading, refresh } = useNotifications();

  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button variant="ghost" size="icon" className="relative" id="notifications-bell">
          <Bell className="h-5 w-5" />
          {unreadCount > 0 && (
            <span className="absolute top-0 right-0 h-4 w-4 rounded-full bg-red-500 text-[10px] font-medium text-white flex items-center justify-center animate-pulse">
              {unreadCount > 9 ? '9+' : unreadCount}
            </span>
          )}
        </Button>
      </PopoverTrigger>

      <PopoverContent className="w-80 p-0" align="end">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b">
          <div className="flex items-center gap-2">
            <h4 className="font-medium">Notifications</h4>
            {loading && (
              <RefreshCw className="h-3 w-3 animate-spin text-muted-foreground" />
            )}
          </div>
          <div className="flex items-center gap-1">
            <Button
              variant="ghost"
              size="icon"
              className="h-7 w-7"
              onClick={refresh}
              title="Refresh notifications"
            >
              <RefreshCw className="h-3.5 w-3.5" />
            </Button>
            {unreadCount > 0 && (
              <Button
                variant="ghost"
                size="sm"
                onClick={markAllAsRead}
                className="text-xs h-7 px-2"
                id="mark-all-read-btn"
              >
                Mark all as read
              </Button>
            )}
          </div>
        </div>

        {/* List */}
        <ScrollArea className="h-[340px]">
          {notifications.length > 0 ? (
            <div className="divide-y">
              {notifications.map((notification) => {
                const severity = resolveSeverity(notification);
                const meta = SEVERITY_META[severity] || SEVERITY_META.info;

                return (
                  <div
                    key={notification.id}
                    className={`p-4 flex items-start gap-3 border-l-4 cursor-pointer transition-colors hover:bg-muted/50 ${meta.border} ${!notification.read ? meta.unreadBg : ''}`}
                    onClick={() => markAsRead(notification.id)}
                  >
                    <NotificationIcon type={notification.type} severity={severity} />
                    <div className="flex-1 min-w-0">
                      <p className={`text-sm leading-snug ${!notification.read ? 'font-medium' : 'text-muted-foreground'}`}>
                        {notification.message}
                      </p>
                      <div className="mt-1.5 flex items-center gap-2 flex-wrap">
                        <span className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${meta.badge}`}>
                          {meta.label}
                        </span>
                        <span className="text-xs text-muted-foreground">{notification.time}</span>
                        {!notification.read && (
                          <span className="ml-auto h-2 w-2 rounded-full bg-blue-500 flex-shrink-0" />
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="flex flex-col items-center justify-center h-full gap-2 text-muted-foreground py-12">
              <Bell className="h-8 w-8 opacity-30" />
              <p className="text-sm">No notifications yet</p>
              <p className="text-xs opacity-70">Start a scan to see activity here</p>
            </div>
          )}
        </ScrollArea>

        {/* Footer */}
        {notifications.length > 0 && (
          <div className="border-t p-2 text-center">
            <span className="text-xs text-muted-foreground">
              {unreadCount > 0
                ? `${unreadCount} unread notification${unreadCount > 1 ? 's' : ''}`
                : 'All caught up!'}
            </span>
          </div>
        )}
      </PopoverContent>
    </Popover>
  );
};

export default NotificationsPopover;