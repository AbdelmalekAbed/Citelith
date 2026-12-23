import { fireEvent, render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { Shell } from './Shell';

it('keeps workspace-only navigation unavailable without a verified selection', () => {
  render(<Shell account="fixture" busy={false} logout={vi.fn()}>Choose a workspace</Shell>);
  expect(screen.getByRole('link', { name: 'Citelith' })).toHaveAttribute('href', '/');
  expect(screen.getByRole('button', { name: 'Documents' })).toBeDisabled();
  expect(screen.getByRole('button', { name: 'Search' })).toBeDisabled();
  expect(screen.getByRole('button', { name: 'Evidence Discovery' })).toBeDisabled();
  expect(screen.queryByRole('button', { name: 'Choose workspace' })).toBeNull();
});

it('closes the account panel on outside focus and blocks busy logout', () => {
  const logout = vi.fn();
  render(<Shell account="fixture" busy logout={logout}>Signing out</Shell>);
  const account = screen.getByRole('button', { name: 'Account' });
  fireEvent.click(account);
  fireEvent.click(screen.getByRole('button', { name: 'Sign out' }));
  expect(logout).not.toHaveBeenCalled();
  fireEvent.focusIn(screen.getByRole('button', { name: 'Collapse sidebar' }));
  expect(account).toHaveAttribute('aria-expanded', 'false');
});
