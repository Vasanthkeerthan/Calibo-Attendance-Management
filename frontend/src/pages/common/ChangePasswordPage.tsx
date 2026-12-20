import React, { useState } from "react";
import { apiRequest, setStoredToken } from "../../api/client";

export function ChangePasswordPage() {
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    setErr("");
    if (newPassword !== confirmPassword) {
      setErr("New passwords do not match");
      return;
    }
    try {
      const res = await apiRequest<{ message: string; access_token: string }>("/api/auth/change-password", {
        method: "POST",
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
        }),
      });
      setStoredToken(res.access_token);
      setMsg(res.message);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
    } catch (error: any) {
      setErr(error.message);
    }
  };

  return (
    <div className="row justify-content-center">
      <div className="col-md-6">
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Change Password</h3>
          </div>
          <div className="card-body">
            {msg && (
              <div role="status" className="alert alert-success">
                {msg}
              </div>
            )}
            {err && (
              <div role="alert" className="alert alert-danger">
                {err}
              </div>
            )}
            <form onSubmit={handleSubmit}>
              <div className="mb-3">
                <label htmlFor="ChangePasswordPage-0" className="form-label">
                  Current Password
                </label>
                <input
                  id="ChangePasswordPage-0"
                  type="password"
                  className="form-control"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  required
                />
              </div>
              <div className="mb-3">
                <label htmlFor="ChangePasswordPage-1" className="form-label">
                  New Password
                </label>
                <input
                  id="ChangePasswordPage-1"
                  type="password"
                  className="form-control"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  minLength={6}
                  required
                />
              </div>
              <div className="mb-3">
                <label htmlFor="ChangePasswordPage-2" className="form-label">
                  Confirm New Password
                </label>
                <input
                  id="ChangePasswordPage-2"
                  type="password"
                  className="form-control"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  minLength={6}
                  required
                />
              </div>
              <button type="submit" className="btn btn-primary">
                Update Password
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}
