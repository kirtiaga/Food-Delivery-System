import { useAuth } from '../context/appContexts.js';
import { getDisplayName } from './ProfileMenu.jsx';

export function DashboardWelcome() {
  const { user } = useAuth();
  if (!user) {
    return null;
  }

  return (
    <section aria-label="Welcome" className="dashboard-welcome">
      <h1>Welcome {getDisplayName(user)}</h1>
    </section>
  );
}
