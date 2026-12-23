import { Router, Response } from 'express';
import { pool } from '../db';
import { requireAuth, AuthenticatedRequest } from '../middleware/auth';

const router = Router();
const validPriorities = ['Low', 'Medium', 'High'];

router.use(requireAuth);

router.get('/', async (req: AuthenticatedRequest, res: Response) => {
  try {
    const result = await pool.query(
      'SELECT * FROM todos WHERE user_id = $1 ORDER BY created_at DESC',
      [req.user!.id]
    );
    return res.json(result.rows);
  } catch (error) {
    console.error('Error fetching todos:', error);
    return res.status(500).json({ error: 'Failed to fetch todos' });
  }
});

router.post('/', async (req: AuthenticatedRequest, res: Response) => {
  const { title, priority, due_date } = req.body;

  if (typeof title !== 'string' || !title.trim()) {
    return res.status(400).json({ error: 'Title is required' });
  }

  const selectedPriority = priority ?? 'Medium';
  if (!validPriorities.includes(selectedPriority)) {
    return res.status(400).json({ error: 'Priority must be Low, Medium, or High' });
  }

  if (
    due_date !== undefined && due_date !== null &&
    (typeof due_date !== 'string' ||
      !/^\d{4}-\d{2}-\d{2}$/.test(due_date) ||
      Number.isNaN(Date.parse(`${due_date}T00:00:00Z`)) ||
      new Date(`${due_date}T00:00:00Z`).toISOString().slice(0, 10) !== due_date)
  ) {
    return res.status(400).json({ error: 'Due date must be a valid YYYY-MM-DD date' });
  }

  try {
    const result = await pool.query(
      `INSERT INTO todos (title, priority, due_date, user_id)
       VALUES ($1, $2, $3, $4) RETURNING *`,
      [title.trim(), selectedPriority, due_date || null, req.user!.id]
    );
    return res.status(201).json(result.rows[0]);
  } catch (error) {
    console.error('Error creating todo:', error);
    return res.status(500).json({ error: 'Failed to create todo' });
  }
});

router.patch('/:id', async (req: AuthenticatedRequest, res: Response) => {
  const id = Number(req.params.id);
  if (!Number.isSafeInteger(id) || id < 1) {
    return res.status(400).json({ error: 'Invalid todo ID' });
  }

  const { completed, title, priority, due_date } = req.body;
  const updates: string[] = [];
  const values: unknown[] = [];

  if (typeof completed === 'boolean') {
    values.push(completed);
    updates.push(`completed = $${values.length}`);
  }
  if (typeof title === 'string' && title.trim()) {
    values.push(title.trim());
    updates.push(`title = $${values.length}`);
  }
  if (priority !== undefined) {
    if (!validPriorities.includes(priority)) {
      return res.status(400).json({ error: 'Priority must be Low, Medium, or High' });
    }
    values.push(priority);
    updates.push(`priority = $${values.length}`);
  }
  if (due_date !== undefined) {
    if (
      due_date !== null &&
      (typeof due_date !== 'string' ||
        !/^\d{4}-\d{2}-\d{2}$/.test(due_date) ||
        Number.isNaN(Date.parse(`${due_date}T00:00:00Z`)) ||
        new Date(`${due_date}T00:00:00Z`).toISOString().slice(0, 10) !== due_date)
    ) {
      return res.status(400).json({ error: 'Due date must be a valid YYYY-MM-DD date or null' });
    }
    values.push(due_date);
    updates.push(`due_date = $${values.length}`);
  }

  if (!updates.length) {
    return res.status(400).json({ error: 'No valid fields to update' });
  }

  values.push(id);
  values.push(req.user!.id);

  try {
    const result = await pool.query(
      `UPDATE todos SET ${updates.join(', ')}
       WHERE id = $${values.length - 1} AND user_id = $${values.length}
       RETURNING *`,
      values
    );
    if (!result.rows.length) {
      return res.status(404).json({ error: 'Todo not found' });
    }
    return res.json(result.rows[0]);
  } catch (error) {
    console.error('Error updating todo:', error);
    return res.status(500).json({ error: 'Failed to update todo' });
  }
});

router.delete('/:id', async (req: AuthenticatedRequest, res: Response) => {
  const id = Number(req.params.id);
  if (!Number.isSafeInteger(id) || id < 1) {
    return res.status(400).json({ error: 'Invalid todo ID' });
  }

  try {
    const result = await pool.query(
      'DELETE FROM todos WHERE id = $1 AND user_id = $2 RETURNING *',
      [id, req.user!.id]
    );
    if (!result.rows.length) {
      return res.status(404).json({ error: 'Todo not found' });
    }
    return res.json({ message: 'Todo deleted successfully', todo: result.rows[0] });
  } catch (error) {
    console.error('Error deleting todo:', error);
    return res.status(500).json({ error: 'Failed to delete todo' });
  }
});

export default router;
