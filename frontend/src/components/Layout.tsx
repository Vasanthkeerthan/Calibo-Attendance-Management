import {
  IconBell,
  IconBolt,
  IconCalendarEvent,
  IconCalendarStats,
  IconChalkboard,
  IconChartBar,
  IconBulb,
  IconChecklist,
  IconFlame,
  IconDashboard,
  IconFileSpreadsheet,
  IconHistory,
  IconKey,
  IconLayoutSidebar,
  IconLogout,
  IconMenu2,
  IconMoon,
  IconSearch,
  IconSparkles,
  IconSettings,
  IconSun,
  IconUser,
  IconUsers,
  IconUsersGroup,
} from "@tabler/icons-react";
import React, { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { NotificationItem } from "../types";
import { AssistantPanel } from "./AssistantPanel";
import { CaliboLogo } from "./CaliboLogo";
import { Dialog, Loading, Toast, usePreference } from "./Workspace";

interface NavItem {
  label: string;
  to: string;
  icon: React.ReactNode;
}

export function Layout() {
  const { user, logout, theme, toggleTheme } = useAuth();
  const navigate = useNavigate();
  const [panel, open] = useState("");
  const [query, search] = useState("");
  const [unread, filter] = useState(false);
  const [notifCat, setNotifCat] = useState("");
  const [liveResults, setLiveResults] = useState<{ learners: any[]; batches: any[]; trainers: any[] } | null>(null);
  const [collapsed, toggle] = usePreference("academy_compact");
  const [error, fail] = useState("");
  const { pathname } = useLocation();
  function close() {
    open("");
    search("");
  }
  useEffect(() => {
    function shortcut(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (!document.querySelector("dialog[open]")) open("Search");
      }
    }
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, []);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);

  const noticeVersion = useRef(0);
  const loadNotifications = async () => {
    const version = ++noticeVersion.current;
    const params = new URLSearchParams({ category: notifCat, unread_only: String(unread) });
    try {
      const res = await apiRequest<{ unread_count: number; items: NotificationItem[] }>(`/api/notifications?${params}`);
      if (version !== noticeVersion.current) return;
      fail("");
      setNotifications(res.items);
      setUnreadCount(res.unread_count);
    } catch {
      if (version === noticeVersion.current) fail("Unable to load notifications");
    }
  };

  useEffect(() => {
    if (panel !== "Search" || !query.trim() || user?.role === "learner") {
      setLiveResults(null);
      return;
    }
    let active = true;
    setLiveResults(null);
    const t = setTimeout(() => {
      apiRequest<{ learners: any[]; batches: any[]; trainers: any[] }>(`/api/operations/search?q=${encodeURIComponent(query.trim())}`)
        .then(result => active && setLiveResults(result))
        .catch(() => active && setLiveResults(null));
    }, 200);
    return () => { active = false; clearTimeout(t); };
  }, [panel, query, user?.role]);

  useEffect(() => {
    loadNotifications();
    const timer = setInterval(() => !document.hidden && loadNotifications(), 30000);
    window.addEventListener("academy-notifications", loadNotifications);
    return () => {
      clearInterval(timer);
      window.removeEventListener("academy-notifications", loadNotifications);
    };
  }, [notifCat, unread, user?.id]);

  const markRead = async (id: number) => {
    await apiRequest(`/api/notifications/${id}/read`, { method: "POST" });
    loadNotifications();
  };

  const markAllRead = async () => {
    await apiRequest("/api/notifications/read-all", { method: "POST" });
    loadNotifications();
  };

  const navItems: NavItem[] =
    user?.role === "admin"
      ? [
          { label: "Admin Dashboard", to: "/admin", icon: <IconDashboard size={18} /> },
          { label: "Batch Management", to: "/admin/batches", icon: <IconUsersGroup size={18} /> },
          { label: "Trainer Management", to: "/admin/trainers", icon: <IconChalkboard size={18} /> },
          { label: "Learner Management", to: "/admin/learners", icon: <IconUsers size={18} /> },
          { label: "Attendance Management", to: "/admin/attendance", icon: <IconChecklist size={18} /> },
          { label: "Leave Management", to: "/admin/leaves", icon: <IconCalendarEvent size={18} /> },
          { label: "Reports & Analytics", to: "/admin/reports", icon: <IconChartBar size={18} /> },
          { label: "Intelligence", to: "/admin/intelligence", icon: <IconBulb size={18} /> },
          { label: "Operations & Audit", to: "/admin/operations", icon: <IconHistory size={18} /> },
          { label: "Holidays & Settings", to: "/admin/settings", icon: <IconSettings size={18} /> },
        ]
      : user?.role === "trainer"
        ? [
            { label: "Trainer Dashboard", to: "/trainer", icon: <IconDashboard size={18} /> },
            { label: "My Assigned Batches", to: "/trainer/batches", icon: <IconUsersGroup size={18} /> },
            { label: "Mark Attendance", to: "/trainer/mark-attendance", icon: <IconChecklist size={18} /> },
            { label: "Attendance History", to: "/trainer/history", icon: <IconHistory size={18} /> },
            { label: "Leave Requests", to: "/trainer/leaves", icon: <IconCalendarEvent size={18} /> },
            { label: "Batch Reports", to: "/trainer/reports", icon: <IconFileSpreadsheet size={18} /> },
            { label: "Intelligence", to: "/trainer/intelligence", icon: <IconBulb size={18} /> },
            { label: "Submission Tracker", to: "/trainer/operations", icon: <IconChecklist size={18} /> },
          ]
        : [
            { label: "Learner Dashboard", to: "/learner", icon: <IconDashboard size={18} /> },
            {
              label: "My Attendance Calendar",
              to: "/learner/calendar",
              icon: <IconCalendarStats size={18} />,
            },
            { label: "Apply for Leave", to: "/learner/apply-leave", icon: <IconCalendarEvent size={18} /> },
            { label: "My Commitment", to: "/learner/commitment", icon: <IconFlame size={18} /> },
            { label: "My Leave Applications", to: "/learner/leaves", icon: <IconHistory size={18} /> },
          ];

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  const account = [
    { to: "/profile", label: "My Profile", icon: <IconUser size={18} /> },
    { to: "/change-password", label: "Change Password", icon: <IconKey size={18} /> },
  ];
  const all = [...navItems, ...account];
  const title = all.find((item) => item.to === pathname)?.label;
  const quick = navItems.filter((item) =>
    /\/(reports|attendance|leaves|apply-leave|mark-attendance|calendar)$/.test(item.to),
  );
  const results = (panel === "Quick actions" ? quick : all).filter((item) =>
    item.label.toLowerCase().includes(query.trim().toLowerCase()),
  );
  const links = (items: NavItem[]) =>
    items.map(({ to, label, icon }) => (
      <NavLink end key={to} to={to} title={label} aria-label={label} onClick={close}>
        {icon}
        <span>{label}</span>
      </NavLink>
    ));
  const navigation = (
    <nav className="rail" aria-label="Portal">
      <CaliboLogo variant="inverse" size={42} />
      <small>{user?.role} portal</small>
      {links(navItems)}
      <hr />
      {links(account)}
      <button aria-label="Sign out" title="Sign out" onClick={handleLogout}>
        <IconLogout size={18} />
        <span>Sign Out</span>
      </button>
    </nav>
  );
  const notices = notifications.filter((n) => (!unread || !n.is_read) && (!notifCat || (n.type.startsWith(notifCat + "_"))));
  return (
    <div className={collapsed ? "workspace compact" : "workspace"}>
      <a href="#main" className="visually-hidden-focusable">
        Skip to content
      </a>
      <aside>{navigation}</aside>
      <header className="command">
        <button
          className="desktop"
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          aria-expanded={!collapsed}
          onClick={toggle}
        >
          <IconLayoutSidebar />
        </button>
        <CaliboLogo size={34} showText={false} />
        <button className="mobile" aria-label="Open navigation" onClick={() => open("Navigation")}>
          <IconMenu2 />
        </button>
        <button
          className="finder"
          aria-label="Search pages ⌘ / Ctrl K"
          aria-keyshortcuts="Control+k Meta+k"
          onClick={() => open("Search")}
        >
          <IconSearch />
          <span>Search pages</span>
          <kbd aria-hidden>⌘ / Ctrl K</kbd>
        </button>
        <button aria-label="Calibo Assistant" onClick={() => open("Assistant")}>
          <IconSparkles />
          <span>Assistant</span>
        </button>
        <button aria-label="Quick actions" onClick={() => open("Quick actions")}>
          <IconBolt />
          <span>Quick actions</span>
        </button>
        <button title="Toggle Light / Dark Theme" aria-label="Toggle theme" onClick={toggleTheme}>
          {theme === "dark" ? <IconSun /> : <IconMoon />}
        </button>
        <button
          aria-label={"Notifications, " + unreadCount + " unread"}
          onClick={() => {
            loadNotifications();
            open("Notifications");
          }}
        >
          <IconBell />
          {unreadCount > 0 && <b>{unreadCount}</b>}
        </button>
        <Link to="/profile" title="My Profile">
          <span className="visually-hidden">My Profile </span>
          <strong>{user?.full_name?.slice(0, 2).toUpperCase()}</strong>
          <span>
            {user?.full_name}
            <small>
              {user?.role} · {user?.code}
            </small>
          </span>
        </Link>
      </header>
      <Toast />
      <main id="main" tabIndex={-1}>
        <nav aria-label="Breadcrumb" className="crumb">
          <Link to={"/" + user?.role}>{user?.role} portal</Link> / {title}
        </nav>
        <React.Suspense fallback={<Loading />}>
          <Outlet />
        </React.Suspense>
      </main>
      <nav className="dock">{links([navItems[0], ...quick])}</nav>
      {panel && (
        <Dialog label={panel} close={close} kind={panel === "Navigation" ? "drawer" : ""}>
          {panel === "Navigation" ? (
            navigation
          ) : panel === "Assistant" ? (
            <AssistantPanel close={close} />
          ) : (
            <div className="panel">
              <div className="card-header">
                <h2>{panel}</h2>
                <button aria-label="Close" className="btn-close ms-auto" onClick={close} />
              </div>
              {panel === "Notifications" ? (
                <>
                  <div className="p-3 d-flex flex-wrap gap-2">
                    <button className="btn btn-sm" aria-pressed={unread} onClick={() => filter(!unread)}>
                      {unread ? "Show all" : "Unread only"}
                    </button>
                    <select aria-label="Notification category" className="form-select form-select-sm w-auto" value={notifCat} onChange={(e) => setNotifCat(e.target.value)}>
                      <option value="">All types</option>
                      <option value="leave">Leave</option>
                      <option value="attendance">Attendance</option>
                    </select>
                    {!!unreadCount && (
                      <button
                        className="btn btn-primary"
                        onClick={() => markAllRead().catch(() => fail("Could not update notifications"))}
                      >
                        Mark all read
                      </button>
                    )}
                  </div>
                  {error ||
                    (!notices.length && <p className="p-3">No {unread ? "unread " : ""}notifications</p>)}
                  {notices.map((n) => (
                    <button
                      key={n.id}
                      className={"notice " + (!n.is_read ? "new" : "")}
                      onClick={async () => {
                        try {
                          if (!n.is_read) await markRead(n.id);
                          close();
                          if (n.type.startsWith("leave_")) navigate("/" + user?.role + "/leaves");
                          else if (n.type.startsWith("attendance_")) navigate("/" + user?.role + "/operations");
                        } catch {
                          fail("Could not mark notification read");
                        }
                      }}
                    >
                      <strong>
                        {!n.is_read && "● "}
                        {n.title}
                      </strong>
                      {n.message}
                      <small>{new Date(n.created_at).toLocaleString()}</small>
                    </button>
                  ))}
                </>
              ) : (
                <div className="choices">
                  {panel === "Search" && (
                    <input maxLength={80}
                      className="form-control"
                      aria-label="Find a page"
                      placeholder="Find a page…"
                      value={query}
                      onChange={(e) => search(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" && results.length) {
                          navigate(results[0].to);
                          close();
                        }
                      }}
                    />
                  )}
                  {links(results)}
                  {liveResults && [...liveResults.learners, ...liveResults.batches, ...liveResults.trainers].map((item) => (
                    <Link key={item.to + item.label} to={item.to} onClick={close}>
                      <span>{item.label}</span>
                      <small className="ms-auto text-muted">{item.subtitle}</small>
                    </Link>
                  ))}
                  {!results.length && !(liveResults && (liveResults.learners.length || liveResults.batches.length || liveResults.trainers.length)) && "No matching pages or records"}
                </div>
              )}
            </div>
          )}
        </Dialog>
      )}
    </div>
  );
}
