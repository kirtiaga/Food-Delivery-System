import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';

import { AuthContext } from './context/appContexts.js';
import { formatProfileRole, getProfileInitials, ProfileMenu } from './pages/ProfileMenu.jsx';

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
    expect(getProfileInitials('Alex Customer')).toBe('A');
    expect(getProfileInitials('  Madonna  ')).toBe('M');
    expect(getProfileInitials('')).toBe('?');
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
    expect(screen.queryByRole('menu', { name: 'Account menu' })).not.toBeInTheDocument();
    expect(screen.queryByRole('menuitem', { name: 'Sign out' })).not.toBeInTheDocument();

    fireEvent.click(button);

    const menu = screen.getByRole('menu', { name: 'Account menu' });
    expect(menu).toHaveTextContent('Alex Customer');
    expect(menu).toHaveTextContent('alex@example.com');
    expect(menu).toHaveTextContent('Customer');
    expect(screen.queryByRole('menuitem', { name: 'Profile' })).not.toBeInTheDocument();
    expect(screen.getByRole('menuitem', { name: 'Change password' })).toHaveAttribute(
      'href',
      '/change-password',
    );
    expect(screen.getByRole('menuitem', { name: 'Sign out' })).toBeVisible();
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
    expect(screen.queryByRole('menu', { name: 'Account menu' })).not.toBeInTheDocument();

    fireEvent.click(button);
    fireEvent.pointerDown(screen.getByRole('button', { name: 'Outside' }));
    expect(screen.queryByRole('menu', { name: 'Account menu' })).not.toBeInTheDocument();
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
    fireEvent.click(screen.getByRole('menuitem', { name: 'Sign out' }));
    expect(signOut).toHaveBeenCalledTimes(1);
  });

  it('hides the profile icon when nobody is signed in', () => {
    renderMenu(null);
    expect(screen.queryByRole('button', { name: /Account menu/ })).not.toBeInTheDocument();
  });
});
