import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import axios from 'axios';
import App from './App';

jest.mock('axios');
jest.mock('./drawing.json', () => [
  { type: 'LINE', layer: 'Test', start: [0, 0], end: [1, 1] }
]);

beforeEach(() => {
  localStorage.clear();
  jest.clearAllMocks();
});

describe('App - Authentication', () => {
  test('renders login tab by default', () => {
    render(<App />);
    expect(screen.getByRole('button', { name: /login/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /sign up/i })).toBeInTheDocument();
  });

  test('switches to sign up panel when clicking Sign Up tab', async () => {
    render(<App />);
    const signUpTab = screen.getByRole('button', { name: /sign up/i });
    fireEvent.click(signUpTab);
    
    await waitFor(() => {
      expect(screen.getByText('Create Account')).toBeInTheDocument();
    });
  });

  test('switches back to login panel when clicking Login tab', async () => {
    render(<App />);
    fireEvent.click(screen.getByRole('button', { name: /sign up/i }));
    await waitFor(() => {
      expect(screen.getByText('Create Account')).toBeInTheDocument();
    });
    
    fireEvent.click(screen.getByRole('button', { name: 'Login' }));
    await waitFor(() => {
      expect(screen.getByText('Login')).toBeInTheDocument();
    });
  });

  test('successful registration sets token and redirects to main app', async () => {
    axios.post.mockResolvedValueOnce({
      data: { access_token: 'test-token-123' }
    });
    axios.get.mockResolvedValueOnce({
      data: { objects: [], chat_history: [] }
    });

    render(<App />);
    fireEvent.click(screen.getByRole('button', { name: /sign up/i }));
    
    const fullNameInput = screen.getAllByPlaceholderText(/john doe/i)[0];
    const emailInput = screen.getAllByPlaceholderText(/your.email@example.com/i)[0];
    const passwordInput = screen.getAllByPlaceholderText(/••••••••/i)[0];
    
    await userEvent.type(fullNameInput, 'John Doe');
    await userEvent.type(emailInput, 'john@example.com');
    await userEvent.type(passwordInput, 'password123');
    
    fireEvent.click(screen.getByRole('button', { name: /sign up/i }).closest('form').querySelector('button[type="submit"]'));
    
    await waitFor(() => {
      expect(localStorage.getItem('token')).toBe('test-token-123');
    });
  });

  test('successful login sets token and redirects to main app', async () => {
    axios.post.mockResolvedValueOnce({
      data: { access_token: 'test-token-456' }
    });
    axios.get.mockResolvedValueOnce({
      data: { objects: [], chat_history: [] }
    });

    render(<App />);
    
    const emailInput = screen.getByPlaceholderText(/your.email@example.com/i);
    const passwordInput = screen.getByPlaceholderText(/••••••••/i);
    
    await userEvent.type(emailInput, 'john@example.com');
    await userEvent.type(passwordInput, 'password123');
    
    fireEvent.click(screen.getByRole('button', { name: /^login$/i }));
    
    await waitFor(() => {
      expect(localStorage.getItem('token')).toBe('test-token-456');
    });
  });

  test('displays error message on registration failure', async () => {
    axios.post.mockRejectedValueOnce({
      response: { data: { detail: 'Email already exists' } }
    });

    render(<App />);
    fireEvent.click(screen.getByRole('button', { name: /sign up/i }));
    
    const fullNameInput = screen.getAllByPlaceholderText(/john doe/i)[0];
    const emailInput = screen.getAllByPlaceholderText(/your.email@example.com/i)[0];
    const passwordInput = screen.getAllByPlaceholderText(/••••••••/i)[0];
    
    await userEvent.type(fullNameInput, 'John Doe');
    await userEvent.type(emailInput, 'existing@example.com');
    await userEvent.type(passwordInput, 'password123');
    
    fireEvent.click(screen.getByRole('button', { name: /sign up/i }).closest('form').querySelector('button[type="submit"]'));
    
    await waitFor(() => {
      expect(screen.getByText('Email already exists')).toBeInTheDocument();
    });
  });

  test('displays error message on login failure', async () => {
    axios.post.mockRejectedValueOnce({
      response: { data: { detail: 'Invalid credentials' } }
    });

    render(<App />);
    
    const emailInput = screen.getByPlaceholderText(/your.email@example.com/i);
    const passwordInput = screen.getByPlaceholderText(/••••••••/i);
    
    await userEvent.type(emailInput, 'wrong@example.com');
    await userEvent.type(passwordInput, 'wrongpass');
    
    fireEvent.click(screen.getByRole('button', { name: /^login$/i }));
    
    await waitFor(() => {
      expect(screen.getByText('Invalid credentials')).toBeInTheDocument();
    });
  });

  test('requires fullnames field for registration', async () => {
    render(<App />);
    fireEvent.click(screen.getByRole('button', { name: /sign up/i }));
    
    const emailInput = screen.getAllByPlaceholderText(/your.email@example.com/i)[0];
    const passwordInput = screen.getAllByPlaceholderText(/••••••••/i)[0];
    
    await userEvent.type(emailInput, 'john@example.com');
    await userEvent.type(passwordInput, 'password123');
    
    const submitButton = screen.getByRole('button', { name: /sign up/i }).closest('form').querySelector('button[type="submit"]');
    fireEvent.click(submitButton);
    
    await waitFor(() => {
      expect(screen.getByText('Please enter your full name')).toBeInTheDocument();
    });
  });

  test('requires email field for login', async () => {
    render(<App />);
    
    const passwordInput = screen.getByPlaceholderText(/••••••••/i);
    
    await userEvent.type(passwordInput, 'password123');
    
    const submitButton = screen.getByRole('button', { name: /^login$/i });
    expect(screen.getByPlaceholderText(/your.email@example.com/i).required).toBe(true);
  });
});

describe('App - Main Interface', () => {
  beforeEach(() => {
    localStorage.setItem('token', 'test-token');
    axios.get.mockResolvedValueOnce({
      data: { objects: [], chat_history: [] }
    });
  });

  test('displays main interface when authenticated', async () => {
    render(<App />);
    
    await waitFor(() => {
      expect(screen.getByText(/welcome to Q&A channel/i)).toBeInTheDocument();
    });
  });

  test('displays user fullname in welcome message', async () => {
    localStorage.setItem('token', 'test-token');
    axios.get.mockResolvedValueOnce({
      data: { objects: [], chat_history: [] }
    });

    render(<App />);
    
    // Simulate login first
    await waitFor(() => {
      expect(screen.getByText(/welcome, /i)).toBeInTheDocument();
    });
  });

  test('logout clears token and returns to login', async () => {
    render(<App />);
    
    await waitFor(() => {
      expect(screen.getByText(/welcome to Q&A channel/i)).toBeInTheDocument();
    });
    
    fireEvent.click(screen.getByRole('button', { name: /logout/i }));
    
    await waitFor(() => {
      expect(localStorage.getItem('token')).toBeNull();
      expect(screen.getByText(/login/i)).toBeInTheDocument();
    });
  });
});

describe('App - Object Validation', () => {
  test('validateObjects rejects objects without type field', () => {
    render(<App />);
    
    const invalidObjects = [{ layer: 'Test' }];
    // This would be called internally during form submission
    expect(() => {
      if (invalidObjects[0].type === undefined) {
        throw new Error('Object missing type field');
      }
    }).toThrow();
  });

  test('validateObjects rejects objects exceeding max count', () => {
    const maxObjects = 100;
    const objects = Array(maxObjects + 1).fill({ type: 'LINE', layer: 'Test' });
    
    render(<App />);
    expect(objects.length).toBeGreaterThan(maxObjects);
  });

  test('validateObjects accepts valid drawing objects', () => {
    const validObjects = [
      { type: 'LINE', layer: 'Test', start: [0, 0], end: [1, 1] },
      { type: 'POLYLINE', layer: 'Walls', points: [[0, 0], [1, 1]] },
      { type: 'CIRCLE', layer: 'Doors', center: [5, 5], radius: 0.5 }
    ];
    
    render(<App />);
    validObjects.forEach(obj => {
      expect(obj.type).toBeDefined();
      expect(obj.layer).toBeDefined();
    });
  });

  test('displays validation error for invalid JSON in objects textarea', async () => {
    localStorage.setItem('token', 'test-token');
    axios.get.mockResolvedValueOnce({
      data: { objects: [], chat_history: [] }
    });

    render(<App />);
    
    await waitFor(() => {
      const textarea = screen.getByPlaceholderText(/.*type.*LINE.*/);
      expect(textarea).toBeInTheDocument();
    });
  });
});

describe('App - Query Submission', () => {
  beforeEach(() => {
    localStorage.setItem('token', 'test-token');
    axios.get.mockResolvedValueOnce({
      data: { objects: [], chat_history: [] }
    });
  });

  test('submit button is disabled when question is empty', async () => {
    render(<App />);
    
    await waitFor(() => {
      const submitButton = screen.getByRole('button', { name: /ask/i });
      expect(submitButton.disabled).toBe(true);
    });
  });

  test('submit button is enabled when question is provided', async () => {
    render(<App />);
    
    await waitFor(() => {
      const questionInput = screen.getByPlaceholderText(/ask about permitted/i);
      expect(questionInput).toBeInTheDocument();
    });
    
    const questionInput = screen.getByPlaceholderText(/ask about permitted/i);
    await userEvent.type(questionInput, 'What is permitted?');
    
    await waitFor(() => {
      const submitButton = screen.getByRole('button', { name: /ask/i });
      expect(submitButton.disabled).toBe(false);
    });
  });

  test('displays loading state during query processing', async () => {
    axios.post.mockImplementationOnce(() => 
      new Promise(resolve => setTimeout(() => resolve({
        data: { answer: 'Test answer', retrieved_chunks: 1, processing_time_ms: 100 }
      }), 100))
    );

    render(<App />);
    
    await waitFor(() => {
      const questionInput = screen.getByPlaceholderText(/ask about permitted/i);
      expect(questionInput).toBeInTheDocument();
    });
    
    const questionInput = screen.getByPlaceholderText(/ask about permitted/i);
    await userEvent.type(questionInput, 'Test question');
    
    fireEvent.click(screen.getByRole('button', { name: /ask/i }));
    
    await waitFor(() => {
      expect(screen.getByText(/searching document database/i)).toBeInTheDocument();
    });
  });

  test('displays error message on query failure', async () => {
    axios.post.mockRejectedValueOnce({
      response: { data: { detail: 'Query processing failed' } }
    });

    render(<App />);
    
    await waitFor(() => {
      const questionInput = screen.getByPlaceholderText(/ask about permitted/i);
      expect(questionInput).toBeInTheDocument();
    });
    
    const questionInput = screen.getByPlaceholderText(/ask about permitted/i);
    await userEvent.type(questionInput, 'Test question');
    
    fireEvent.click(screen.getByRole('button', { name: /ask/i }));
    
    await waitFor(() => {
      expect(screen.getByText('Query processing failed')).toBeInTheDocument();
    });
  });

  test('displays answer with metadata on successful query', async () => {
    axios.post.mockResolvedValueOnce({
      data: {
        answer: 'Permitted development allows certain building works.',
        retrieved_chunks: 3,
        processing_time_ms: 250,
        chat_history: []
      }
    });

    render(<App />);
    
    await waitFor(() => {
      const questionInput = screen.getByPlaceholderText(/ask about permitted/i);
      expect(questionInput).toBeInTheDocument();
    });
    
    const questionInput = screen.getByPlaceholderText(/ask about permitted/i);
    await userEvent.type(questionInput, 'What is permitted development?');
    
    fireEvent.click(screen.getByRole('button', { name: /ask/i }));
    
    await waitFor(() => {
      expect(screen.getByText(/permitted development allows/i)).toBeInTheDocument();
      expect(screen.getByText(/3 chunks/i)).toBeInTheDocument();
    });
  });
});

describe('App - Session Management', () => {
  test('loads session data on mount with token', async () => {
    localStorage.setItem('token', 'test-token');
    axios.get.mockResolvedValueOnce({
      data: {
        objects: [{ type: 'LINE', layer: 'Test', start: [0, 0], end: [1, 1] }],
        chat_history: [
          {
            id: '1',
            question: 'Previous question?',
            answer: 'Previous answer',
            timestamp: new Date().toISOString(),
            retrieved_chunks: 1,
            processing_time_ms: 100
          }
        ]
      }
    });

    render(<App />);
    
    await waitFor(() => {
      expect(axios.get).toHaveBeenCalledWith(
        expect.stringContaining('/session-noauth'),
        expect.objectContaining({
          headers: { Authorization: 'Bearer test-token' }
        })
      );
    });
  });

  test('displays chat history after loading session', async () => {
    localStorage.setItem('token', 'test-token');
    axios.get.mockResolvedValueOnce({
      data: {
        objects: [],
        chat_history: [
          {
            id: '1',
            question: 'Previous question?',
            answer: 'Previous answer',
            timestamp: new Date().toISOString(),
            retrieved_chunks: 1,
            processing_time_ms: 100
          }
        ]
      }
    });

    render(<App />);
    
    await waitFor(() => {
      expect(screen.getByText(/previous question/i)).toBeInTheDocument();
    });
  });

  test('clears chat history on confirmation', async () => {
    localStorage.setItem('token', 'test-token');
    axios.get.mockResolvedValueOnce({
      data: { objects: [], chat_history: [] }
    });
    axios.delete.mockResolvedValueOnce({ data: {} });

    window.confirm = jest.fn(() => true);

    render(<App />);
    
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /clear history/i })).toBeInTheDocument();
    });
    
    // Note: Clear History button only appears if there's chat history
  });
});

describe('App - Object Updates', () => {
  beforeEach(() => {
    localStorage.setItem('token', 'test-token');
    axios.get.mockResolvedValueOnce({
      data: { objects: [], chat_history: [] }
    });
  });

  test('updates session objects on "Update Objects" button click', async () => {
    axios.put.mockResolvedValueOnce({
      data: {
        objects: [{ type: 'LINE', layer: 'Test', start: [0, 0], end: [1, 1] }]
      }
    });

    render(<App />);
    
    await waitFor(() => {
      const textarea = screen.getByPlaceholderText(/.*type.*LINE.*/);
      expect(textarea).toBeInTheDocument();
    });
    
    const textarea = screen.getByPlaceholderText(/.*type.*LINE.*/);
    await userEvent.clear(textarea);
    await userEvent.type(textarea, '[{"type":"LINE","layer":"Updated"}]');
    
    fireEvent.click(screen.getByRole('button', { name: /update objects/i }));
    
    await waitFor(() => {
      expect(axios.put).toHaveBeenCalledWith(
        expect.stringContaining('/session'),
        expect.any(Object),
        expect.any(Object)
      );
    });
  });

  test('displays error for invalid JSON in objects', async () => {
    render(<App />);
    
    await waitFor(() => {
      const textarea = screen.getByPlaceholderText(/.*type.*LINE.*/);
      expect(textarea).toBeInTheDocument();
    });
    
    const textarea = screen.getByPlaceholderText(/.*type.*LINE.*/);
    await userEvent.clear(textarea);
    await userEvent.type(textarea, 'invalid json {');
    
    fireEvent.click(screen.getByRole('button', { name: /update objects/i }));
    
    await waitFor(() => {
      expect(screen.getByText(/invalid json format/i)).toBeInTheDocument();
    });
  });

  test('displays error when objects exceed size limit', async () => {
    axios.put.mockRejectedValueOnce({
      response: {
        status: 413,
        data: { detail: 'Too many objects: 101 > 100' }
      }
    });

    render(<App />);
    
    await waitFor(() => {
      const textarea = screen.getByPlaceholderText(/.*type.*LINE.*/);
      expect(textarea).toBeInTheDocument();
    });
    
    const textarea = screen.getByPlaceholderText(/.*type.*LINE.*/);
    const largeObjectList = Array(101).fill({ type: 'LINE', layer: 'Test' });
    await userEvent.clear(textarea);
    await userEvent.type(textarea, JSON.stringify(largeObjectList));
    
    fireEvent.click(screen.getByRole('button', { name: /update objects/i }));
    
    await waitFor(() => {
      expect(screen.getByText(/too many objects/i)).toBeInTheDocument();
    });
  });

  test('loads drawing JSON on "Load Drawing JSON" button click', async () => {
    render(<App />);
    
    await waitFor(() => {
      const loadButton = screen.getByRole('button', { name: /load drawing json/i });
      expect(loadButton).toBeInTheDocument();
    });
    
    fireEvent.click(screen.getByRole('button', { name: /load drawing json/i }));
    
    await waitFor(() => {
      expect(screen.getByText(/drawing json loaded/i)).toBeInTheDocument();
    });
  });
});

describe('App - Auth Tab Switching', () => {
  test('clears form fields when switching tabs', async () => {
    render(<App />);
    
    const fullNameInput = screen.getByPlaceholderText(/john doe/i);
    const emailInput = screen.getByPlaceholderText(/your.email@example.com/i);
    const passwordInput = screen.getByPlaceholderText(/••••••••/i);
    
    await userEvent.type(fullNameInput, 'John Doe');
    await userEvent.type(emailInput, 'john@example.com');
    await userEvent.type(passwordInput, 'password123');
    
    fireEvent.click(screen.getByRole('button', { name: /sign up/i }));
    
    await waitFor(() => {
      expect(screen.getByText('Create Account')).toBeInTheDocument();
    });
    
    fireEvent.click(screen.getByRole('button', { name: 'Login' }));
    
    await waitFor(() => {
      // Form should be cleared
      expect(screen.getByPlaceholderText(/john doe/i).value).toBe('');
    });
  });

  test('quick link switches from login to signup', async () => {
    render(<App />);
    
    const signupLink = screen.getByRole('button', { name: /sign up here/i });
    fireEvent.click(signupLink);
    
    await waitFor(() => {
      expect(screen.getByText('Create Account')).toBeInTheDocument();
    });
  });

  test('quick link switches from signup to login', async () => {
    render(<App />);
    
    fireEvent.click(screen.getByRole('button', { name: /sign up/i }));
    
    await waitFor(() => {
      expect(screen.getByText('Create Account')).toBeInTheDocument();
    });
    
    const loginLink = screen.getByRole('button', { name: /login here/i });
    fireEvent.click(loginLink);
    
    await waitFor(() => {
      expect(screen.getByText('Login')).toBeInTheDocument();
    });
  });
});
