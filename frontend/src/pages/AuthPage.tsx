import { FormEvent, useState } from "react";
import { ArrowRight, Eye, EyeOff, Leaf, LockKeyhole, Phone } from "lucide-react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { Alert } from "../components/ui";
import { errorMessage } from "../lib/api";
import { roleHome, useAuth } from "../lib/auth";

export default function AuthPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { user, signIn } = useAuth();
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const from = (location.state as { from?: string } | null)?.from;
  if (user) return <Navigate to={from && from !== "/login" ? from : roleHome(user.role)} replace />;

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      const me = await signIn(phone, password);
      navigate(from && from !== "/login" ? from : roleHome(me.role), { replace: true });
    } catch (caught) {
      setError(errorMessage(caught, "Sign in failed. Please try again."));
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="auth-page">
      <div className="auth-card">
        <div className="auth-brand">
          <span className="brand-mark" aria-hidden="true"><Leaf size={22} /></span>
          <span><strong>J-AGRIC AI</strong><small>Secure account access</small></span>
        </div>

        <div className="auth-heading">
          <h1>Sign in to your account</h1>
          <p>Farmers, extension officers and administrators sign in here with a phone number and password.</p>
        </div>

        <form onSubmit={handleSubmit} className="auth-form">
          <label htmlFor="phone">Phone number</label>
          <div className="input-with-icon">
            <Phone size={18} aria-hidden="true" />
            <input id="phone" name="phone" type="tel" value={phone} onChange={(event) => setPhone(event.target.value)} placeholder="08012345678" autoComplete="tel" required />
          </div>

          <label htmlFor="password">Password</label>
          <div className="input-with-icon">
            <LockKeyhole size={18} aria-hidden="true" />
            <input
              id="password"
              name="password"
              type={showPassword ? "text" : "password"}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="Enter your password"
              autoComplete="current-password"
              required
            />
            <button className="password-toggle" type="button" aria-label={showPassword ? "Hide password" : "Show password"} onClick={() => setShowPassword((visible) => !visible)}>
              {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
            </button>
          </div>

          <Alert kind="error">{error}</Alert>

          <button className="button button-primary auth-submit" type="submit" disabled={loading}>
            {loading ? "Signing in..." : "Sign in"}
            {!loading && <ArrowRight size={18} />}
          </button>
        </form>

        <p className="auth-help">
          Farmer account not created yet? <Link to="/farmer/register">Register here</Link>
        </p>
      </div>
    </section>
  );
}
