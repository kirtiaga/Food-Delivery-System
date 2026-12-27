import { ThemeSelector } from './ThemeSelector.jsx';
export function LoadingState({ message }) {
  if (message) {
    return (
      <div className="loading-state loading-state-inline" role="status">
        {message}
      </div>
    );
  }
  return (
    <main className="loading-state" aria-live="polite">
      Restoring your session...
    </main>
  );
}

export function AuthLayout({ children, eyebrow, title, description }) {
  return (
    <main className="auth-page">
      <section className="auth-card">
        <div className="auth-card-header">
          <div className="brand-mark" aria-hidden="true">
            FD
          </div>
          <ThemeSelector />
        </div>
        <p className="eyebrow">{eyebrow}</p>
        <h1>{title}</h1>
        <p className="intro">{description}</p>
        {children}
      </section>
      <aside className="auth-aside">
        <div>
          <p className="eyebrow">Good food, closer</p>
          <h2>One platform for every part of the journey.</h2>
          <p>Customers, restaurants, and riders can sign in to their workspace.</p>
        </div>
        <span className="aside-orbit orbit-one" />
        <span className="aside-orbit orbit-two" />
      </aside>
    </main>
  );
}
