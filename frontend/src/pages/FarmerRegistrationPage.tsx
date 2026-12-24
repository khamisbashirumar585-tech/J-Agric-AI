import { FormEvent, useState } from "react";
import { ArrowRight, Sprout } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import ProfileFields, { EMPTY_PROFILE, ProfileValues, profilePayload } from "../components/ProfileFields";
import { Alert } from "../components/ui";
import { ApiError, api, errorMessage } from "../lib/api";
import { roleHome, useAuth } from "../lib/auth";

export default function FarmerRegistrationPage() {
  const navigate = useNavigate();
  const { user, signIn, refresh } = useAuth();
  const [account, setAccount] = useState({ full_name: "", phone: "", password: "" });
  const [profile, setProfile] = useState<ProfileValues>(EMPTY_PROFILE);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const staffSignedIn = user !== null && user.role !== "farmer";

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      if (!user) {
        try {
          await api.post("/auth/register", account);
        } catch (caught) {
          // A previous attempt may have created the account but not the profile: carry on and sign in.
          if (!(caught instanceof ApiError && caught.status === 409)) throw caught;
        }
        await signIn(account.phone, account.password);
      }
      try {
        await api.post("/farmers/me", profilePayload(profile));
      } catch (caught) {
        if (!(caught instanceof ApiError && caught.status === 409)) throw caught;
      }
      await refresh();
      navigate("/dashboard", { replace: true });
    } catch (caught) {
      setError(errorMessage(caught, "Registration could not be completed."));
    } finally {
      setLoading(false);
    }
  }

  if (staffSignedIn) {
    return (
      <section className="notice-page">
        <div className="notice-card">
          <h1>You are signed in as staff</h1>
          <p>Farmer registration is for farmers. Sign out first if you want to register a farmer account.</p>
          <Link className="button button-primary" to={roleHome(user.role)}>Go to my dashboard</Link>
        </div>
      </section>
    );
  }

  return (
    <section className="registration-page">
      <div className="registration-card">
        <div className="registration-heading">
          <span className="stage-icon"><Sprout size={28} /></span>
          <div>
            <p className="eyebrow">Farmer profile</p>
            <h1>Register as a farmer</h1>
          </div>
        </div>

        <form className="registration-form" onSubmit={handleSubmit}>
          {!user && (
            <fieldset>
              <legend>Account information</legend>
              <div className="form-grid">
                <label>
                  Full name
                  <input value={account.full_name} onChange={(event) => setAccount({ ...account, full_name: event.target.value })} minLength={2} autoComplete="name" required />
                </label>
                <label>
                  Phone number
                  <input type="tel" value={account.phone} onChange={(event) => setAccount({ ...account, phone: event.target.value })} placeholder="08012345678" autoComplete="tel" required />
                </label>
                <label className="full-width">
                  Password (at least 8 characters)
                  <input type="password" value={account.password} onChange={(event) => setAccount({ ...account, password: event.target.value })} minLength={8} autoComplete="new-password" required />
                </label>
              </div>
            </fieldset>
          )}
          {user && <Alert kind="info">Signed in as {user.full_name}. Complete your farm details below.</Alert>}

          <ProfileFields values={profile} onChange={setProfile} />

          <Alert kind="error">{error}</Alert>

          <button className="button button-primary registration-submit" type="submit" disabled={loading || !profile.ward_id}>
            {loading ? "Creating profile..." : "Create farmer profile"}
            {!loading && <ArrowRight size={18} />}
          </button>
          {!user && <p className="auth-help">Already registered? <Link to="/login">Sign in</Link></p>}
        </form>
      </div>
    </section>
  );
}
