import React, { useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../../api/client";
import { Access } from "../../components/Access";

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [step, setStep] = useState<"request" | "reset">("request");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const handleRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setMessage("");
    try {
      const res = await apiRequest<{ message: string; demo_reset_token?: string }>(
        "/api/auth/forgot-password",
        { method: "POST", body: JSON.stringify({ email }) },
      );
      setMessage(res.message);
      if (import.meta.env.DEV && res.demo_reset_token) {
        setToken(res.demo_reset_token);
      }
      setStep("reset");
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setMessage("");
    try {
      const res = await apiRequest<{ message: string }>("/api/auth/reset-password", {
        method: "POST",
        body: JSON.stringify({ token, new_password: newPassword }),
      });
      setMessage(res.message);
      setNewPassword("");
      setToken("");
      setStep("request");
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <Access>
      <div className="card card-md shadow-sm">
        <div className="card-body">
          <h2 className="card-title text-center mb-3">Reset Password</h2>
          {message && (
            <div role="status" className="alert alert-success">
              {message}
            </div>
          )}
          {error && (
            <div role="alert" className="alert alert-danger">
              {error}
            </div>
          )}

          {step === "request" ? (
            <form onSubmit={handleRequest}>
              <div className="mb-3">
                <label htmlFor="ForgotPasswordPage-0" className="form-label">
                  Registered Email
                </label>
                <input
                  id="ForgotPasswordPage-0"
                  type="email"
                  className="form-control"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
              </div>
              <button type="submit" className="btn btn-primary w-100">
                Generate Reset Token
              </button>
            </form>
          ) : (
            <form onSubmit={handleReset}>
              <div className="mb-3">
                <label htmlFor="ForgotPasswordPage-1" className="form-label">
                  Reset Token
                </label>
                <input
                  id="ForgotPasswordPage-1"
                  type="password"
                  autoComplete="one-time-code"
                  className="form-control"
                  value={token}
                  onChange={(e) => setToken(e.target.value)}
                  required
                />
              </div>
              <div className="mb-3">
                <label htmlFor="ForgotPasswordPage-2" className="form-label">
                  New Password
                </label>
                <input
                  id="ForgotPasswordPage-2"
                  type="password"
                  className="form-control"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  minLength={6}
                  required
                />
              </div>
              <button type="submit" className="btn btn-primary w-100">
                Reset Password
              </button>
            </form>
          )}
        </div>
        <div className="card-footer text-center">
          <Link to="/login">Back to Sign In</Link>
        </div>
      </div>
    </Access>
  );
}
