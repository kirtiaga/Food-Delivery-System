import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';

import { AuthContext } from './context/appContexts.js';
import {
  formatProfileRole,
  getDisplayName,
  getProfileInitial,
  ProfileMenu,
} from './pages/ProfileMenu.jsx';

function renderMenu(user, signOut = vi.fn()) {
  return render(
    <MemoryRouter>
      <AuthContext.Provider value={{ user, signOut }}>
        <ProfileMenu />
        <button type="button">Outside</button>
      </AuthContext.Provider>
    </MemoryRouter>,
  );
}

describe('profile initials and roles', () => {
  it('uses the first letter of the user name', () => {
    expect(getProfileInitial('Alex Customer')).toBe('A');
    expect(getProfileInitial('  Madonna  ')).toBe('M');
    expect(getProfileInitial('')).toBe('?');
  });

  it('uses a fallback display name', () => {
    expect(getDisplayName({ fullName: 'Alex Customer' })).toBe('Alex Customer');
    expect(getDisplayName({})).toBe('Signed-in user');
  });

  it('shows readable role labels', () => {
    expect(formatProfileRole('CUSTOMER')).toBe('Customer');
    expect(formatProfileRole('ADMIN')).toBe('Administrator');
    expect(formatProfileRole('CHEF')).toBe('CHEF');
  });
});

describe('profile menu', () => {
  it('opens the signed-in name and account actions from the profile icon', () => {
    renderMenu({
      fullName: 'Alex Customer',
      email: 'alex@example.com',
      role: 'CUSTOMER',
    });

    const button = screen.getByRole('button', { name: 'Account menu for Alex Customer' });
    expect(button).toHaveTextContent('A');
    expect(screen.queryByLabelText('Account menu')).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Sign out' })).not.toBeInTheDocument();

    fireEvent.click(button);

    const panel = screen.getByLabelText('Account menu');
    expect(panel).toHaveTextContent('Alex Customer');
    expect(panel).toHaveTextContent('alex@example.com');
    expect(panel).toHaveTextContent('Customer');
    expect(screen.queryByRole('link', { name: 'Profile' })).not.toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Change password' })).toHaveAttribute(
      'href',
      '/change-password',
    );
    expect(screen.getByRole('button', { name: 'Sign out' })).toBeVisible();
    expect(button).toHaveAttribute('aria-expanded', 'true');
  });

  it('closes the account menu with Escape or an outside click', () => {
    renderMenu({
      fullName: 'Alex Customer',
      email: 'alex@example.com',
      role: 'CUSTOMER',
    });

    const button = screen.getByRole('button', { name: 'Account menu for Alex Customer' });
    fireEvent.click(button);
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(screen.queryByLabelText('Account menu')).not.toBeInTheDocument();

    fireEvent.click(button);
    fireEvent.pointerDown(screen.getByRole('button', { name: 'Outside' }));
    expect(screen.queryByLabelText('Account menu')).not.toBeInTheDocument();
  });

  it('signs out from the profile menu', async () => {
    const signOut = vi.fn().mockResolvedValue(undefined);
    renderMenu(
      {
        fullName: 'Alex Customer',
        email: 'alex@example.com',
        role: 'CUSTOMER',
      },
      signOut,
    );

    fireEvent.click(screen.getByRole('button', { name: 'Account menu for Alex Customer' }));
    fireEvent.click(screen.getByRole('button', { name: 'Sign out' }));
    expect(signOut).toHaveBeenCalledTimes(1);
  });

  it('hides the profile icon when nobody is signed in', () => {
    renderMenu(null);
    expect(screen.queryByRole('button', { name: /Account menu/ })).not.toBeInTheDocument();
  });
});
