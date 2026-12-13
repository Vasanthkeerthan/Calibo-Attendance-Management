import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { IconLock, IconLogin, IconUser } from "@tabler/icons-react";
import { useAuth } from "../../context/AuthContext";

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const user = await login(identifier, password);
      navigate(`/${user.role}`);
    } catch (err: any) {
      setError(err.message || "Login failed");
    } finally {
      setSubmitting(false);
    }
  };

  const quickFill = (id: string, pwd: string) => {
    setIdentifier(id);
    setPassword(pwd);
  };

  return (
    <div className="page page-center min-vh-100 bg-body-tertiary">
      <div className="container container-tight py-4">
        <div className="text-center mb-4">
          <div className="d-inline-flex align-items-center gap-2">
            <span className="avatar avatar-md bg-primary text-white fw-bold fs-3">CA</span>
            <div className="text-start">
              <div className="h2 m-0">Calibo AI Academy</div>
              <div className="text-muted small">Attendance & Leave Tracking System</div>
            </div>
          </div>
        </div>

        <div className="card card-md shadow-sm">
          <div className="card-body">
            <h2 className="h2 text-center mb-4">Sign in to your account</h2>
            {error && <div className="alert alert-danger">{error}</div>}
            <form onSubmit={handleSubmit}>
              <div className="mb-3">
                <label className="form-label">Email or Username</label>
                <div className="input-icon">
                  <span className="input-icon-addon"><IconUser size={16} /></span>
                  <input
                    type="text"
                    className="form-control"
                    placeholder="you@calibo.ai or username"
                    value={identifier}
                    onChange={(e) => setIdentifier(e.target.value)}
                    required
                  />
                </div>
              </div>
              <div className="mb-3">
                <label className="form-label d-flex justify-content-between">
                  <span>Password</span>
                  <Link to="/forgot-password" className="small">Forgot password?</Link>
                </label>
                <div className="input-icon">
                  <span className="input-icon-addon"><IconLock size={16} /></span>
                  <input
                    type="password"
                    className="form-control"
                    placeholder="Your password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                  />
                </div>
              </div>
              <div className="form-footer">
                <button type="submit" className="btn btn-primary w-100" disabled={submitting}>
                  <IconLogin size={18} className="me-2" />
                  {submitting ? "Signing in..." : "Sign in"}
                </button>
              </div>
            </form>
          </div>
          <div className="card-footer bg-body-secondary">
            <div className="text-muted small mb-2 fw-semibold">Demo Quick-Fill Accounts:</div>
            <div className="d-flex flex-wrap gap-2">
              <button
                type="button"
                className="btn btn-sm btn-outline-primary"
                onClick={() => quickFill("admin@calibo.ai", "Admin@123")}
              >
                Admin Demo
              </button>
              <button
                type="button"
                className="btn btn-sm btn-outline-success"
                onClick={() => quickFill("karthik.trainer@calibo.ai", "Trainer@123")}
              >
                Trainer Demo
              </button>
              <button
                type="button"
                className="btn btn-sm btn-outline-info"
                onClick={() => quickFill("ananya.learner@calibo.ai", "Learner@123")}
              >
                Learner Demo
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
