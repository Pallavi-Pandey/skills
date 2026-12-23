import { useCallback, useEffect, useState } from 'react';
import { Check, Trash2, Circle, CalendarDays, Flag } from 'lucide-react';
import { getGreeting } from '@todo-app/shared';
import {
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Tooltip,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid
} from 'recharts';

type Priority = 'Low' | 'Medium' | 'High';

interface Todo {
  id: number;
  title: string;
  completed: boolean;
  created_at: string;
  priority: Priority;
  due_date: string | null;
}

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:3000/api';

export default function TodoApp() {
  const [todos, setTodos] = useState<Todo[]>([]);
  const [newTodo, setNewTodo] = useState('');
  const [priority, setPriority] = useState<Priority>('Medium');
  const [dueDate, setDueDate] = useState('');
  const [filter, setFilter] = useState<'all' | 'active' | 'completed'>('all');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [token, setToken] = useState(() => sessionStorage.getItem('smarttask_token') || '');
  const [authMode, setAuthMode] = useState<'login' | 'register'>('login');
  const [authEmail, setAuthEmail] = useState('');
  const [authPassword, setAuthPassword] = useState('');
  const [authBusy, setAuthBusy] = useState(false);
  const [otpStep, setOtpStep] = useState(false);
  const [otpCode, setOtpCode] = useState('');

  const [forgotPasswordStep, setForgotPasswordStep] = useState(false);
  const [resetToken, setResetToken] = useState(
    () => new URLSearchParams(window.location.search).get('resetToken') || ''
  );
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [resetMessage, setResetMessage] = useState('');

  const handleForgotPassword = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setError('');
    setResetMessage('');
    setAuthBusy(true);

    try {
      const response = await fetch(`${API_URL}/auth/forgot-password`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: authEmail.trim() }),
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.error || 'Could not process the request');
      }

      setResetMessage(
        result.message || 'If a verified account exists, a reset link will be sent.'
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not request a password reset');
    } finally {
      setAuthBusy(false);
    }
  };

  const handleResetPassword = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setError('');
    setResetMessage('');

    if (newPassword !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    if (newPassword.length < 8 || newPassword.length > 72) {
      setError('Password must be between 8 and 72 characters.');
      return;
    }

    setAuthBusy(true);

    try {
      const response = await fetch(`${API_URL}/auth/reset-password`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          token: resetToken,
          password: newPassword,
        }),
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.error || 'Could not reset the password');
      }

      window.history.replaceState({}, document.title, window.location.pathname);
      setResetMessage(result.message || 'Password updated successfully.');
      setNewPassword('');
      setConfirmPassword('');
      setResetToken('');
      setAuthMode('login');
      setForgotPasswordStep(false);
      alert(result.message || 'Password updated successfully. You can now log in.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not reset the password');
    } finally {
      setAuthBusy(false);
    }
  };

  // Stable across renders; only changes when the token changes.
  const authHeaders = useCallback(
    (extra: Record<string, string> = {}) => ({
      ...extra,
      Authorization: `Bearer ${token}`
    }),
    [token]
  );

  const handleAuth = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setError('');
    setAuthBusy(true);

    try {
      const response = await fetch(`${API_URL}/auth/${authMode}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: authEmail.trim(),
          password: authPassword,
        }),
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.error || 'Authentication failed');
      }

      if (authMode === 'register' && result.requiresVerification) {
        setOtpStep(true);
        setOtpCode('');
        setAuthPassword('');
        setError('');
        return;
      }

      if (!result.token) {
        throw new Error('The server did not return a login token');
      }

      sessionStorage.setItem('smarttask_token', result.token);
      setToken(result.token);
      setAuthPassword('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not authenticate');
    } finally {
      setAuthBusy(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setError('');
    setAuthBusy(true);

    try {
      const response = await fetch(`${API_URL}/auth/verify-email`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: authEmail.trim(),
          code: otpCode.trim(),
        }),
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.error || 'Verification failed');
      }

      setOtpStep(false);
      setOtpCode('');
      setAuthMode('login');
      setError('');
      alert('Email verified successfully. You can now log in.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Verification failed');
    } finally {
      setAuthBusy(false);
    }
  };

  const handleResendOtp = async () => {
    setError('');
    setAuthBusy(true);

    try {
      const response = await fetch(`${API_URL}/auth/resend-otp`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: authEmail.trim() }),
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.error || 'Could not resend the code');
      }

      setOtpStep(true);
      setOtpCode('');
      setError('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not resend the code');
    } finally {
      setAuthBusy(false);
    }
  };

  // Stable across renders; only uses state setters and sessionStorage.
  const logout = useCallback(() => {
    sessionStorage.removeItem('smarttask_token');
    setToken('');
    setTodos([]);
    setError('');
    setAuthPassword('');
    setOtpStep(false);
    setOtpCode('');
  }, []);

  const loadTodos = useCallback(async () => {
    setLoading(true);
    setError('');

    try {
      const response = await fetch(`${API_URL}/todos`, { headers: authHeaders() });

      if (response.status === 401) {
        logout();
        throw new Error('Your session expired. Please log in again.');
      }

      if (!response.ok) throw new Error('Could not load tasks');

      const data: Todo[] = await response.json();
      setTodos(data);
    } catch (error) {
      console.error('Failed to load todos:', error);
      setError(
        error instanceof Error
          ? error.message
          : 'Could not load tasks. Check that the backend is running.'
      );
    } finally {
      setLoading(false);
    }
  }, [authHeaders, logout]);

  useEffect(() => {
    if (!token) return;

    let cancelled = false;

    const timeoutId = window.setTimeout(() => {
      if (!cancelled) {
        void loadTodos();
      }
    }, 0);

    return () => {
      cancelled = true;
      window.clearTimeout(timeoutId);
    };
  }, [token, loadTodos]);

  const addTodo = async () => {
    if (!newTodo.trim()) {
      setError('Please enter a task title.');
      return;
    }

    setError('');

    try {
      const response = await fetch(`${API_URL}/todos`, {
        method: 'POST',
        headers: authHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({
          title: newTodo.trim(),
          priority,
          due_date: dueDate || null
        })
      });

      if (!response.ok) {
        const result = await response.json();
        throw new Error(result.error || 'Could not add task');
      }

      const todo: Todo = await response.json();
      setTodos(current => [todo, ...current]);
      setNewTodo('');
      setPriority('Medium');
      setDueDate('');
    } catch (error) {
      console.error('Failed to add todo:', error);
      setError(error instanceof Error ? error.message : 'Could not add task');
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') void addTodo();
  };

  const toggleTodo = async (id: number) => {
    const todo = todos.find(t => t.id === id);
    if (!todo) return;

    setError('');

    try {
      const response = await fetch(`${API_URL}/todos/${id}`, {
        method: 'PATCH',
        headers: authHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ completed: !todo.completed })
      });

      if (!response.ok) throw new Error('Could not update task');
      const updated: Todo = await response.json();

      setTodos(current => current.map(t => t.id === id ? updated : t));
    } catch (error) {
      console.error('Failed to toggle todo:', error);
      setError('Could not update task. Please try again.');
    }
  };

  const deleteTodo = async (id: number) => {
    setError('');

    try {
      const response = await fetch(`${API_URL}/todos/${id}`, {
        method: 'DELETE',
        headers: authHeaders()
      });

      if (!response.ok) throw new Error('Could not delete task');
      setTodos(current => current.filter(t => t.id !== id));
    } catch (error) {
      console.error('Failed to delete todo:', error);
      setError('Could not delete task. Please try again.');
    }
  };

  const filteredTodos = todos.filter(todo => {
    if (filter === 'active') return !todo.completed;
    if (filter === 'completed') return todo.completed;
    return true;
  });

  const activeCount = todos.filter(t => !t.completed).length;
  const completedCount = todos.filter(t => t.completed).length;

  const today = new Date();
  const todayKey = today.getFullYear() + "-" + String(today.getMonth() + 1).padStart(2, "0") + "-" + String(today.getDate()).padStart(2, "0");

  const overdueCount = todos.filter(
    todo => !todo.completed && todo.due_date !== null && todo.due_date.slice(0, 10) < todayKey
  ).length;

  const statusChartData = [
    { name: 'Active', value: activeCount, fill: '#6366f1' },
    { name: 'Completed', value: completedCount, fill: '#22c55e' },
    { name: 'Overdue', value: overdueCount, fill: '#ef4444' }
  ];

  const priorityChartData = [
    { name: 'Low', value: todos.filter(todo => (todo.priority || 'Medium') === 'Low').length, fill: '#22c55e' },
    { name: 'Medium', value: todos.filter(todo => (todo.priority || 'Medium') === 'Medium').length, fill: '#f59e0b' },
    { name: 'High', value: todos.filter(todo => (todo.priority || 'Medium') === 'High').length, fill: '#ef4444' }
  ];

  const priorityStyle: Record<Priority, string> = {
    Low: 'bg-green-100 text-green-700',
    Medium: 'bg-amber-100 text-amber-700',
    High: 'bg-red-100 text-red-700'
  };

  const formatDueDate = (date: string) => {
    const datePart = date.slice(0, 10);
    const [year, month, day] = datePart.split('-').map(Number);
    return new Date(year, month - 1, day).toLocaleDateString(undefined, {
      day: 'numeric',
      month: 'short',
      year: 'numeric'
    });
  };

  if (resetToken) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 flex items-center justify-center p-4">
        <div className="w-full max-w-md bg-white rounded-2xl shadow-xl p-8">
          <h1 className="text-3xl font-bold text-indigo-700 mb-2">SmartTask</h1>
          <h2 className="text-xl font-semibold text-gray-800 mb-2">Reset your password</h2>
          <p className="text-gray-500 mb-6">
            Choose a new password for your account.
          </p>

          <form onSubmit={handleResetPassword} className="space-y-4">
            <label className="block text-sm font-medium text-gray-700">
              New password
              <input
                required
                minLength={8}
                maxLength={72}
                type="password"
                autoComplete="new-password"
                value={newPassword}
                onChange={e => setNewPassword(e.target.value)}
                className="mt-1 w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:border-indigo-500"
                placeholder="At least 8 characters"
              />
            </label>

            <label className="block text-sm font-medium text-gray-700">
              Confirm new password
              <input
                required
                minLength={8}
                maxLength={72}
                type="password"
                autoComplete="new-password"
                value={confirmPassword}
                onChange={e => setConfirmPassword(e.target.value)}
                className="mt-1 w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:border-indigo-500"
                placeholder="Enter the password again"
              />
            </label>

            {error && (
              <p role="alert" className="p-3 bg-red-50 text-red-700 rounded-lg text-sm">
                {error}
              </p>
            )}

            <button
              disabled={authBusy}
              type="submit"
              className="w-full px-6 py-3 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-60 font-medium"
            >
              {authBusy ? 'Please wait...' : 'Update password'}
            </button>
          </form>
        </div>
      </div>
    );
  }

  if (!token) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 flex items-center justify-center p-4">
        <div className="w-full max-w-md bg-white rounded-2xl shadow-xl p-8">
          <h1 className="text-3xl font-bold text-indigo-700 mb-2">SmartTask</h1>

          {forgotPasswordStep ? (
            <>
              <h2 className="text-xl font-semibold text-gray-800 mb-2">
                Forgot your password?
              </h2>
              <p className="text-gray-500 mb-6">
                Enter your email and we will send you a password reset link.
                Check your inbox and spam folder for the email from
                noreply@smarttask.space.
              </p>
              <form onSubmit={handleForgotPassword} className="space-y-4">
                <label className="block text-sm font-medium text-gray-700">
                  Email
                  <input
                    required
                    type="email"
                    autoComplete="email"
                    value={authEmail}
                    onChange={e => setAuthEmail(e.target.value)}
                    className="mt-1 w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:border-indigo-500"
                    placeholder="you@example.com"
                  />
                </label>

                {error && (
                  <p role="alert" className="p-3 bg-red-50 text-red-700 rounded-lg text-sm">
                    {error}
                  </p>
                )}

                {resetMessage && (
                  <p role="status" className="p-3 bg-green-50 text-green-700 rounded-lg text-sm">
                    {resetMessage}
                  </p>
                )}

                <button
                  disabled={authBusy}
                  type="submit"
                  className="w-full px-6 py-3 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-60 font-medium"
                >
                  {authBusy ? 'Please wait...' : 'Send reset link'}
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setForgotPasswordStep(false);
                    setError('');
                    setResetMessage('');
                  }}
                  className="w-full text-sm text-indigo-600 hover:underline"
                >
                  Back to login
                </button>
              </form>
            </>
          ) : otpStep ? (
            <>
              <h2 className="text-xl font-semibold text-gray-800 mb-2">
                Verify your email
              </h2>
              <p className="text-gray-500 mb-6">
                Enter the six-digit verification code sent to your email.
                Check your inbox and spam folder for the email from
                noreply@smarttask.space.
              </p>

              <form onSubmit={handleVerifyOtp} className="space-y-4">
                <label className="block text-sm font-medium text-gray-700">
                  Verification code
                  <input
                    required
                    type="text"
                    inputMode="numeric"
                    autoComplete="one-time-code"
                    pattern="[0-9]{6}"
                    maxLength={6}
                    value={otpCode}
                    onChange={e => setOtpCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
                    className="mt-1 w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:border-indigo-500"
                    placeholder="123456"
                  />
                </label>

                {error && (
                  <p role="alert" className="p-3 bg-red-50 text-red-700 rounded-lg text-sm">
                    {error}
                  </p>
                )}

                <button
                  disabled={authBusy}
                  type="submit"
                  className="w-full px-6 py-3 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-60 font-medium"
                >
                  {authBusy ? 'Please wait...' : 'Verify email'}
                </button>

                <button
                  disabled={authBusy}
                  type="button"
                  onClick={() => void handleResendOtp()}
                  className="w-full px-6 py-3 bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 disabled:opacity-60 font-medium"
                >
                  Resend code
                </button>

                <button
                  disabled={authBusy}
                  type="button"
                  onClick={() => {
                    setOtpStep(false);
                    setOtpCode('');
                    setError('');
                  }}
                  className="w-full text-sm text-indigo-600 hover:underline"
                >
                  Back to login or registration
                </button>
              </form>
            </>
          ) : (
            <>
              <p className="text-gray-500 mb-6">Sign in to manage your tasks.</p>

              <div className="flex gap-2 mb-6">
                <button
                  type="button"
                  onClick={() => {
                    setAuthMode('login');
                    setError('');
                  }}
                  className={`flex-1 py-2 rounded-lg font-medium ${
                    authMode === 'login'
                      ? 'bg-indigo-600 text-white'
                      : 'bg-gray-100 text-gray-600'
                  }`}
                >
                  Login
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setAuthMode('register');
                    setError('');
                  }}
                  className={`flex-1 py-2 rounded-lg font-medium ${
                    authMode === 'register'
                      ? 'bg-indigo-600 text-white'
                      : 'bg-gray-100 text-gray-600'
                  }`}
                >
                  Register
                </button>
              </div>

              <form onSubmit={handleAuth} className="space-y-4">
                <label className="block text-sm font-medium text-gray-700">
                  Email
                  <input
                    required
                    type="email"
                    autoComplete="email"
                    value={authEmail}
                    onChange={e => setAuthEmail(e.target.value)}
                    className="mt-1 w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:border-indigo-500"
                    placeholder="you@example.com"
                  />
                </label>

                <label className="block text-sm font-medium text-gray-700">
                  Password
                  <input
                    required
                    minLength={8}
                    type="password"
                    autoComplete={authMode === 'login' ? 'current-password' : 'new-password'}
                    value={authPassword}
                    onChange={e => setAuthPassword(e.target.value)}
                    className="mt-1 w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:border-indigo-500"
                    placeholder="At least 8 characters"
                  />
                </label>

                {authMode === 'login' && (
                  <div className="text-right">
                    <button
                      type="button"
                      onClick={() => {
                        setForgotPasswordStep(true);
                        setError('');
                        setResetMessage('');
                      }}
                      className="text-sm text-indigo-600 hover:underline"
                    >
                      Forgot Password?
                    </button>
                  </div>
                )}

                {authMode === 'login' && (
                  <button
                    type="button"
                    disabled={authBusy}
                    onClick={() => void handleResendOtp()}
                    className="w-full text-sm text-indigo-600 hover:underline"
                  >
                    Verify email / Resend code
                  </button>
                )}

                {error && (
                  <p role="alert" className="p-3 bg-red-50 text-red-700 rounded-lg text-sm">
                    {error}
                  </p>
                )}

                <button
                  disabled={authBusy}
                  type="submit"
                  className="w-full px-6 py-3 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-60 font-medium"
                >
                  {authBusy
                    ? 'Please wait...'
                    : authMode === 'login'
                      ? 'Log in'
                      : 'Create account'}
                </button>
              </form>
            </>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 py-8 px-4">
      <div className="max-w-2xl mx-auto">
        <div className="bg-white rounded-2xl shadow-xl p-8">
          <h1 className="text-4xl font-bold text-gray-800 mb-2">SmartTask</h1>
          <div className="flex items-center justify-between gap-3 mb-8">
            <p className="text-gray-500">{getGreeting()}</p>
            <button onClick={logout} className="px-3 py-2 rounded-lg bg-gray-100 text-gray-700 hover:bg-gray-200 text-sm font-medium">Log out</button>
          </div>

          <section className="mb-8">
            <div className="mb-4">
              <h2 className="text-xl font-bold text-gray-800">Analytics Dashboard</h2>
              <p className="text-sm text-gray-500">A quick overview of your tasks</p>
            </div>

            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-5">
              <div className="rounded-xl border border-indigo-100 bg-indigo-50 p-4">
                <p className="text-sm text-indigo-700">Total tasks</p>
                <p className="text-3xl font-bold text-indigo-900">{todos.length}</p>
              </div>
              <div className="rounded-xl border border-blue-100 bg-blue-50 p-4">
                <p className="text-sm text-blue-700">Active</p>
                <p className="text-3xl font-bold text-blue-900">{activeCount}</p>
              </div>
              <div className="rounded-xl border border-green-100 bg-green-50 p-4">
                <p className="text-sm text-green-700">Completed</p>
                <p className="text-3xl font-bold text-green-900">{completedCount}</p>
              </div>
              <div className="rounded-xl border border-red-100 bg-red-50 p-4">
                <p className="text-sm text-red-700">Overdue</p>
                <p className="text-3xl font-bold text-red-900">{overdueCount}</p>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="rounded-xl border border-gray-200 p-4">
                <h3 className="font-semibold text-gray-800 mb-3">Task Status</h3>
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={statusChartData}
                        dataKey="value"
                        nameKey="name"
                        cx="50%"
                        cy="50%"
                        outerRadius={75}
                        label={({ name, value }) => `${name}: ${value}`}
                      >
                        {statusChartData.map(entry => (
                          <Cell key={entry.name} fill={entry.fill} />
                        ))}
                      </Pie>
                      <Tooltip />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="rounded-xl border border-gray-200 p-4">
                <h3 className="font-semibold text-gray-800 mb-3">Tasks by Priority</h3>
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={priorityChartData} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="name" />
                      <YAxis allowDecimals={false} />
                      <Tooltip />
                      <Bar dataKey="value" name="Tasks" radius={[6, 6, 0, 0]}>
                        {priorityChartData.map(entry => (
                          <Cell key={entry.name} fill={entry.fill} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          </section>

          <div className="mb-8 space-y-3">
            <input
              type="text"
              value={newTodo}
              onChange={e => setNewTodo(e.target.value)}
              onKeyDown={handleKeyPress}
              placeholder="What needs to be done?"
              className="w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:outline-none focus:border-indigo-500"
            />

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <label className="text-sm font-medium text-gray-600">
                Priority
                <select
                  value={priority}
                  onChange={e => setPriority(e.target.value as Priority)}
                  className="mt-1 w-full px-3 py-2 border border-gray-200 rounded-lg bg-white text-gray-800"
                >
                  <option value="Low">Low</option>
                  <option value="Medium">Medium</option>
                  <option value="High">High</option>
                </select>
              </label>

              <label className="text-sm font-medium text-gray-600">
                Due date
                <span className="relative mt-1 block">
                  <CalendarDays size={18} className="absolute left-3 top-3 text-gray-400 pointer-events-none" />
                  <input
                    type="date"
                    value={dueDate}
                    onChange={e => setDueDate(e.target.value)}
                    className="w-full pl-10 pr-3 py-2 border border-gray-200 rounded-lg bg-white text-gray-800"
                  />
                </span>
              </label>
            </div>

            <button
              onClick={() => void addTodo()}
              className="w-full px-6 py-3 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors font-medium"
            >
              Add task
            </button>
          </div>

          {error && (
            <p role="alert" className="mb-4 p-3 bg-red-50 text-red-700 rounded-lg text-sm">
              {error}
            </p>
          )}

          <div className="flex flex-wrap gap-2 mb-6">
            <button onClick={() => setFilter('all')} className={`px-4 py-2 rounded-lg font-medium ${filter === 'all' ? 'bg-indigo-600 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}`}>
              All ({todos.length})
            </button>
            <button onClick={() => setFilter('active')} className={`px-4 py-2 rounded-lg font-medium ${filter === 'active' ? 'bg-indigo-600 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}`}>
              Active ({activeCount})
            </button>
            <button onClick={() => setFilter('completed')} className={`px-4 py-2 rounded-lg font-medium ${filter === 'completed' ? 'bg-indigo-600 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}`}>
              Completed ({completedCount})
            </button>
          </div>

          {loading ? (
            <div className="text-center py-12 text-gray-400">Loading tasks...</div>
          ) : filteredTodos.length === 0 ? (
            <div className="text-center py-12 text-gray-400">
              {filter === 'all' ? 'No tasks yet. Add one above!' : `No ${filter} tasks.`}
            </div>
          ) : (
            <div className="space-y-3">
              {filteredTodos.map(todo => (
                <div key={todo.id} className="flex items-start gap-3 p-4 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors group">
                  <button
                    onClick={() => void toggleTodo(todo.id)}
                    aria-label={todo.completed ? 'Mark task active' : 'Complete task'}
                    className="flex-shrink-0 mt-1"
                  >
                    {todo.completed ? (
                      <span className="w-6 h-6 bg-green-500 rounded-full flex items-center justify-center">
                        <Check size={16} className="text-white" />
                      </span>
                    ) : (
                      <Circle size={24} className="text-gray-300 hover:text-indigo-500" />
                    )}
                  </button>

                  <div className="flex-1 min-w-0">
                    <p className={`break-words ${todo.completed ? 'line-through text-gray-400' : 'text-gray-800'}`}>
                      {todo.title}
                    </p>
                    <div className="flex flex-wrap items-center gap-2 mt-2">
                      <span className={`inline-flex items-center gap-1 px-2 py-1 rounded-full text-xs font-medium ${priorityStyle[todo.priority] || priorityStyle.Medium}`}>
                        <Flag size={12} />
                        {todo.priority || 'Medium'}
                      </span>
                      {todo.due_date && (
                        <span className="inline-flex items-center gap-1 text-xs text-gray-500">
                          <CalendarDays size={13} />
                          {formatDueDate(todo.due_date)}
                        </span>
                      )}
                      {todo.due_date && !todo.completed && todo.due_date.slice(0, 10) < todayKey && (
                        <span className="text-xs font-medium text-red-600">Overdue</span>
                      )}
                    </div>
                  </div>

                  <button
                    onClick={() => void deleteTodo(todo.id)}
                    aria-label="Delete task"
                    className="flex-shrink-0 text-red-500 hover:text-red-600 sm:opacity-0 sm:group-hover:opacity-100 transition-opacity"
                  >
                    <Trash2 size={18} />
                  </button>
                </div>
              ))}
            </div>
          )}

          {todos.length > 0 && (
            <div className="mt-6 text-center text-sm text-gray-500">
              {activeCount} {activeCount === 1 ? 'task' : 'tasks'} remaining
            </div>
          )}
        </div>
      </div>
    </div>
  );
}