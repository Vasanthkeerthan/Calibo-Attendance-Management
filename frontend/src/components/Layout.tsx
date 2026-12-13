import React, { useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  IconBell,
  IconCalendarEvent,
  IconCalendarStats,
  IconChalkboard,
  IconChartBar,
  IconChecklist,
  IconDashboard,
  IconFileSpreadsheet,
  IconHistory,
  IconKey,
  IconLogout,
  IconMoon,
  IconSettings,
  IconSun,
  IconUser,
  IconUsers,
  IconUsersGroup,
} from "@tabler/icons-react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { NotificationItem } from "../types";

interface NavItem {
  label: string;
  to: string;
  icon: React.ReactNode;
}

export function Layout() {
  const { user, logout, theme, toggleTheme } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const notifRef = useRef<HTMLDivElement | null>(null);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);

  useEffect(() => {
    if (!notifOpen) return;
    const handleClickOutside = (e: MouseEvent) => {
      if (notifRef.current && !notifRef.current.contains(e.target as Node)) {
        setNotifOpen(false);
      }
    };
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === "Escape") setNotifOpen(false);
    };
    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [notifOpen]);

  const loadNotifications = async () => {
    try {
      const res = await apiRequest<{ unread_count: number; items: NotificationItem[] }>(
        "/api/notifications"
      );
      setNotifications(res.items);
      setUnreadCount(res.unread_count);
    } catch {
      // silent
    }
  };

  useEffect(() => {
    loadNotifications();
    const timer = setInterval(loadNotifications, 30000);
    return () => clearInterval(timer);
  }, []);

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
        ]
      : [
          { label: "Learner Dashboard", to: "/learner", icon: <IconDashboard size={18} /> },
          { label: "My Attendance Calendar", to: "/learner/calendar", icon: <IconCalendarStats size={18} /> },
          { label: "Apply for Leave", to: "/learner/apply-leave", icon: <IconCalendarEvent size={18} /> },
          { label: "My Leave Applications", to: "/learner/leaves", icon: <IconHistory size={18} /> },
        ];

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <div className="page">
      {/* Tabler Vertical Sidebar */}
      <aside className="navbar navbar-vertical navbar-expand-lg" data-bs-theme="dark">
        <div className="container-fluid">
          <button
            className="navbar-toggler"
            type="button"
            onClick={() => setSidebarOpen((o) => !o)}
            aria-label="Toggle navigation"
          >
            <span className="navbar-toggler-icon" />
          </button>

          <h1 className="navbar-brand navbar-brand-autodark">
            <span className="d-inline-flex align-items-center gap-2 text-white text-decoration-none">
              <span className="avatar avatar-sm bg-primary text-white fw-bold">CA</span>
              <span className="fs-3 fw-bold">Calibo AI</span>
            </span>
          </h1>

          <div className={`collapse navbar-collapse ${sidebarOpen ? "show" : ""}`}>
            <ul className="navbar-nav pt-lg-3">
              <li className="nav-item px-3 mb-2">
                <div className="text-uppercase text-muted fs-5 fw-semibold">
                  {user?.role} Portal
                </div>
              </li>
              {navItems.map((item) => (
                <li className="nav-item" key={item.to}>
                  <NavLink
                    to={item.to}
                    end={item.to === `/${user?.role}`}
                    onClick={() => setSidebarOpen(false)}
                    className={({ isActive }) =>
                      `nav-link ${isActive ? "active fw-semibold text-white bg-primary-lt" : ""}`
                    }
                  >
                    <span className="nav-link-icon d-md-none d-lg-inline-block">
                      {item.icon}
                    </span>
                    <span className="nav-link-title">{item.label}</span>
                  </NavLink>
                </li>
              ))}

              <li className="nav-item mt-auto pt-3 border-top border-secondary-subtle">
                <NavLink
                  to="/profile"
                  onClick={() => setSidebarOpen(false)}
                  className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
                >
                  <span className="nav-link-icon"><IconUser size={18} /></span>
                  <span className="nav-link-title">My Profile</span>
                </NavLink>
              </li>
              <li className="nav-item">
                <NavLink
                  to="/change-password"
                  onClick={() => setSidebarOpen(false)}
                  className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
                >
                  <span className="nav-link-icon"><IconKey size={18} /></span>
                  <span className="nav-link-title">Change Password</span>
                </NavLink>
              </li>
              <li className="nav-item">
                <button
                  type="button"
                  onClick={handleLogout}
                  className="nav-link w-100 text-start border-0 bg-transparent text-danger"
                >
                  <span className="nav-link-icon"><IconLogout size={18} /></span>
                  <span className="nav-link-title">Sign Out</span>
                </button>
              </li>
            </ul>
          </div>
        </div>
      </aside>

      {/* Main Content Wrapper */}
      <div className="page-wrapper">
        <header className="navbar navbar-expand-md d-print-none border-bottom">
          <div className="container-xl">
            <div className="navbar-nav flex-row align-items-center">
              <span className="text-muted small d-none d-sm-inline">
                Calibo AI Academy — Attendance & Leave Tracking System
              </span>
            </div>

            <div className="navbar-nav flex-row order-md-last align-items-center gap-2">
              <button
                type="button"
                className="btn btn-icon btn-ghost-secondary"
                onClick={toggleTheme}
                title="Toggle Light / Dark Theme"
              >
                {theme === "dark" ? <IconSun size={18} /> : <IconMoon size={18} />}
              </button>

              {/* Notification Bell */}
              <div className="nav-item dropdown position-relative" ref={notifRef}>
                <button
                  type="button"
                  className="btn btn-icon btn-ghost-secondary position-relative"
                  onClick={() => setNotifOpen((o) => !o)}
                  aria-label="Notifications"
                  aria-expanded={notifOpen}
                >
                  <IconBell size={18} />
                  {unreadCount > 0 && (
                    <span className="badge bg-red text-white badge-pill position-absolute top-0 end-0">
                      {unreadCount}
                    </span>
                  )}
                </button>

                {notifOpen && (
                  <div
                    className="dropdown-menu dropdown-menu-end show shadow-lg p-0"
                    style={{
                      width: 340,
                      maxWidth: "calc(100vw - 2rem)",
                      position: "absolute",
                      top: "100%",
                      right: 0,
                      left: "auto",
                      marginTop: "0.5rem",
                      zIndex: 1060,
                    }}
                  >
                    <div className="card m-0 border-0">
                      <div className="card-header d-flex justify-content-between align-items-center py-2">
                        <h4 className="card-title m-0 fs-4">Notifications</h4>
                        <div className="d-flex align-items-center gap-2">
                          {unreadCount > 0 && (
                            <button
                              type="button"
                              className="btn btn-link btn-sm p-0"
                              onClick={markAllRead}
                            >
                              Mark all read
                            </button>
                          )}
                          <button
                            type="button"
                            className="btn-close"
                            aria-label="Close notifications"
                            onClick={() => setNotifOpen(false)}
                          />
                        </div>
                      </div>
                      <div className="list-group list-group-flush" style={{ maxHeight: 320, overflowY: "auto" }}>
                        {notifications.length === 0 ? (
                          <div className="list-group-item text-muted text-center py-4">
                            No notifications yet
                          </div>
                        ) : (
                          notifications.map((n) => (
                            <div
                              key={n.id}
                              className={`list-group-item list-group-item-action ${
                                !n.is_read ? "bg-primary-lt" : ""
                              }`}
                              style={{ cursor: "pointer" }}
                              onClick={() => {
                                if (!n.is_read) markRead(n.id);
                                setNotifOpen(false);
                                if (n.type.startsWith("leave_") && user?.role) {
                                  navigate(`/${user.role}/leaves`);
                                }
                              }}
                            >
                              <div className="d-flex justify-content-between align-items-center">
                                <strong className="fs-4">{n.title}</strong>
                                {!n.is_read && <span className="badge bg-primary" />}
                              </div>
                              <div className="text-muted small mt-1">{n.message}</div>
                            </div>
                          ))
                        )}
                      </div>
                    </div>
                  </div>
                )}
              </div>

              {/* User Badge */}
              <div className="nav-item d-flex align-items-center gap-2 ps-2 border-start">
                <span className="avatar avatar-sm bg-blue-lt fw-bold">
                  {user?.full_name?.slice(0, 2).toUpperCase()}
                </span>
                <div className="d-none d-sm-block lh-1">
                  <div className="fw-semibold">{user?.full_name}</div>
                  <div className="mt-1 small text-muted text-uppercase">
                    {user?.role} • {user?.code}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </header>

        <div className="page-body">
          <div className="container-xl">
            <Outlet />
          </div>
        </div>
      </div>
    </div>
  );
}
