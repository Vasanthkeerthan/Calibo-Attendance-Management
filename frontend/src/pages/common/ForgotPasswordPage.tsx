import React, { useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../../api/client";
import { Access } from "../../components/Access";

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const handleRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setMessage("");
    try {
      const res = await apiRequest<{ message: string }>("/api/auth/forgot-password", {
        method: "POST", body: JSON.stringify({ email }),
      });
      setMessage(res.message);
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
                Check Recovery Options
              </button>
            </form>
        </div>
        <div className="card-footer text-center">
          <Link to="/login">Back to Sign In</Link>
        </div>
      </div>
    </Access>
  );
}
