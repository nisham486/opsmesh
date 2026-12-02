import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { App } from '../App';

describe('OpsMesh App', () => {
  it('renders the enterprise login screen when unauthenticated', async () => {
    localStorage.clear();
    render(<App />);
    expect(await screen.findByText('OpsMesh')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Sign In to OpsMesh/i })).toBeInTheDocument();
  });
});
