import { Link } from "react-router-dom";
import { StatusBadge } from "../../components/StatusBadge";
import { useAuth } from "../../context/AuthContext";

export function ProfilePage() {
  const { user } = useAuth();
  if (!user) return null;

  return (
    <div className="row justify-content-center">
      <div className="col-lg-8">
        <div className="card">
          <div className="card-header d-flex justify-content-between align-items-center">
            <h3 className="card-title m-0">User Profile</h3>
            <Link to="/change-password" className="btn btn-outline-primary btn-sm">
              Change Password
            </Link>
          </div>
          <div className="card-body">
            <div className="identity d-flex align-items-center gap-3 mb-4">
              <span className="avatar avatar-lg bg-primary-lt fw-bold fs-2">
                {user.full_name.slice(0, 2).toUpperCase()}
              </span>
              <div>
                <h2 className="m-0">{user.full_name}</h2>
                <div className="text-muted">
                  {user.code} • <span className="text-uppercase">{user.role}</span>
                </div>
              </div>
            </div>

            <div className="datagrid">
              <div className="datagrid-item">
                <div className="datagrid-title">Email</div>
                <div className="datagrid-content">{user.email}</div>
              </div>
              <div className="datagrid-item">
                <div className="datagrid-title">Username</div>
                <div className="datagrid-content">{user.username}</div>
              </div>
              <div className="datagrid-item">
                <div className="datagrid-title">Mobile</div>
                <div className="datagrid-content">{user.mobile || "-"}</div>
              </div>
              <div className="datagrid-item">
                <div className="datagrid-title">Account Status</div>
                <div className="datagrid-content">
                  <StatusBadge status={user.is_active ? "Active" : "Inactive"} />
                </div>
              </div>
              {user.role === "learner" && (
                <>
                  <div className="datagrid-item">
                    <div className="datagrid-title">Assigned Batch</div>
                    <div className="datagrid-content">{user.active_batch_name || "Unassigned"}</div>
                  </div>
                  <div className="datagrid-item">
                    <div className="datagrid-title">Course</div>
                    <div className="datagrid-content">{user.course_name || "-"}</div>
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
