import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { ServiceConnection as App } from './App';

describe('foundation connectivity', () => {
  it('announces pending state while a request is unresolved', () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>(() => {})));
    render(<App />);
    expect(screen.getByRole('status')).toHaveTextContent('Checking connection');
    expect(screen.getByRole('button', { name: 'Checking…' })).toBeDisabled();
  });

  it('connects through the same-origin API and can retry after disconnection', async () => {
    const fetchMock = vi.fn().mockRejectedValueOnce(new TypeError('network'))
      .mockResolvedValueOnce({ ok: true, status: 200, json: async () => ({ status: 'ready' }) });
    vi.stubGlobal('fetch', fetchMock);
    render(<App />);
    expect(await screen.findByText('Unable to connect')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Check again' }));
    expect(await screen.findByText('Service available')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenLastCalledWith('/api/v1/health/ready', expect.objectContaining({ cache: 'no-store' }));
  });

  it('distinguishes a reachable but unready service from a network failure', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, status: 503, json: async () => ({ status: 'not_ready' }) }));
    render(<App />);
    expect(await screen.findByText('Service not ready')).toBeInTheDocument();
  });

  it('reports an unexpected response without claiming readiness', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => ({ status: 'unexpected' }) }));
    render(<App />);
    expect(await screen.findByText('Connection check failed')).toBeInTheDocument();
  });

  it('treats malformed service data as an error, not a disconnected network', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => { throw new SyntaxError('invalid JSON'); } }));
    render(<App />);
    expect(await screen.findByText('Connection check failed')).toBeInTheDocument();
  });
});
