import { useAuth } from "./AuthContext.jsx";
import "./Account.css";

// Shown in place of a signed-in page when the server turns the session down, so the same error does not
// repeat in every section.
export default function SignInRefused() {
  const { retrySession, signOut } = useAuth();
  return (
    <div className="panel account-empty" role="alert">
      <h2>We couldn't confirm your sign-in</h2>
      <p>Your account and saved work are safe. Try again, or sign out and back in. If this keeps happening, the problem is on our side.</p>
      <div>
        <button className="button button-primary" type="button" onClick={retrySession}>Try again</button>
        <button className="button button-secondary" type="button" onClick={signOut}>Sign out</button>
      </div>
    </div>
  );
}
