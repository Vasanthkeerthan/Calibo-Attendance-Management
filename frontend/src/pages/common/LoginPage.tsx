import { IconLock, IconLogin, IconUser } from "@tabler/icons-react";
import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Access } from "../../components/Access";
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

  return (
    <Access>
      <div className="card card-md shadow-sm">
        <div className="card-body">
          <h2 className="h2 text-center mb-4">Sign in to your account</h2>
          {error && (
            <div role="alert" className="alert alert-danger">
              {error}
            </div>
          )}
          <form onSubmit={handleSubmit}>
            <div className="mb-3">
              <label htmlFor="identifier" className="form-label">
                Email or Username
              </label>
              <div className="input-icon">
                <span className="input-icon-addon">
                  <IconUser size={16} />
                </span>
                <input
                  id="identifier"
                  autoComplete="username"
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
              <div className="form-label d-flex justify-content-between">
                <label htmlFor="password">Password</label>
                <Link to="/forgot-password" className="small">
                  Forgot password?
                </Link>
              </div>
              <div className="input-icon">
                <span className="input-icon-addon">
                  <IconLock size={16} />
                </span>
                <input
                  id="password"
                  autoComplete="current-password"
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
      </div>
    </Access>
  );
}
