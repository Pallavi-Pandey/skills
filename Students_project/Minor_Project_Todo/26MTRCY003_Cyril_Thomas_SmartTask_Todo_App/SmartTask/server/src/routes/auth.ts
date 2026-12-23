
import { Router, Request, Response } from 'express';
import bcrypt from 'bcryptjs';
import jwt from 'jsonwebtoken';
import { randomBytes, randomInt, createHash } from 'crypto';
import { pool } from '../db';
import {
  sendVerificationCode,
  sendPasswordResetLink,
} from '../emailService';
const router = Router();

const OTP_EXPIRY_MINUTES = 10;
const RESEND_COOLDOWN_SECONDS = 60;
const MAX_OTP_ATTEMPTS = 2;

const getJwtSecret = (): string => {
  const secret = process.env.JWT_SECRET;
  if (!secret) {
    throw new Error('JWT_SECRET is not configured in server/.env');
  }
  return secret;
};

const createToken = (user: { id: number; email: string }) =>
  jwt.sign({ userId: user.id, email: user.email }, getJwtSecret(), {
    expiresIn: '1h',
  });

const normalizeEmail = (value: unknown): string =>
  typeof value === 'string' ? value.trim().toLowerCase() : '';

const validEmail = (email: string): boolean =>
  /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);

const generateOtp = (): string =>
  randomInt(100000, 1000000).toString();

async function createOtpHash(code: string): Promise<string> {
  return bcrypt.hash(code, 10);
}

async function sendOtp(email: string, code: string): Promise<void> {
  await sendVerificationCode(email, code);
}

router.post('/register', async (req: Request, res: Response) => {
  const email = normalizeEmail(req.body.email);
  const password =
    typeof req.body.password === 'string' ? req.body.password : '';

  if (!validEmail(email)) {
    return res.status(400).json({ error: 'Enter a valid email address' });
  }

  if (password.length < 8) {
    return res.status(400).json({
      error: 'Password must be at least 8 characters',
    });
  }

  if (password.length > 72) {
    return res.status(400).json({
      error: 'Password must be 72 characters or fewer',
    });
  }

  try {
    const existing = await pool.query(
      'SELECT id FROM users WHERE email = $1',
      [email]
    );

    if (existing.rows.length > 0) {
      return res.status(409).json({
        error: 'An account with this email already exists',
      });
    }

    const passwordHash = await bcrypt.hash(password, 12);
    const code = generateOtp();
    const otpHash = await createOtpHash(code);

    const result = await pool.query(
      `INSERT INTO users (
         email,
         password_hash,
         email_verified,
         email_otp_hash,
         email_otp_expires_at,
         email_otp_attempts,
         email_otp_last_sent_at
       )
       VALUES (
         $1, $2, FALSE, $3,
         NOW() + INTERVAL '10 minutes',
         0, NOW()
       )
       RETURNING id, email, created_at`,
      [email, passwordHash, otpHash]
    );

    try {
      await sendOtp(email, code);
    } catch (emailError) {
      console.error('OTP email delivery failed:', emailError);
      return res.status(503).json({
        error:
          'Your account was created, but the verification email could not be sent. Please try resending the code.',
        requiresVerification: true,
      });
    }

    return res.status(201).json({
      message: 'Account created. Check your verification inbox for the OTP.',
      user: result.rows[0],
      requiresVerification: true,
    });
  } catch (error: unknown) {
    if (
      typeof error === 'object' &&
      error !== null &&
      'code' in error &&
      error.code === '23505'
    ) {
      return res.status(409).json({
        error: 'An account with this email already exists',
      });
    }

    console.error('Registration failed:', error);
    return res.status(500).json({ error: 'Registration failed' });
  }
});

router.post('/verify-email', async (req: Request, res: Response) => {
  const email = normalizeEmail(req.body.email);
  const code =
    typeof req.body.code === 'string' ? req.body.code.trim() : '';

  if (!validEmail(email) || !/^\d{6}$/.test(code)) {
    return res.status(400).json({
      error: 'Enter a valid email address and six-digit verification code',
    });
  }

  try {
    const result = await pool.query(
      `SELECT id, email, email_verified, email_otp_hash,
              email_otp_expires_at, email_otp_attempts
       FROM users
       WHERE email = $1`,
      [email]
    );

    if (result.rows.length === 0) {
      return res.status(400).json({
        error: 'Invalid or expired verification code',
      });
    }

    const user = result.rows[0];

    if (user.email_verified) {
      return res.status(200).json({
        message: 'Email is already verified. You can log in.',
      });
    }

    if (
      !user.email_otp_hash ||
      !user.email_otp_expires_at ||
      new Date(user.email_otp_expires_at).getTime() <= Date.now()
    ) {
      return res.status(400).json({
        error: 'Verification code expired. Request a new code.',
      });
    }

    if (user.email_otp_attempts >= MAX_OTP_ATTEMPTS) {
      return res.status(429).json({
        error: 'Too many attempts. Request a new verification code.',
      });
    }

    const matches = await bcrypt.compare(code, user.email_otp_hash);

    if (!matches) {
      const attemptResult = await pool.query(
        `UPDATE users
         SET email_otp_attempts = email_otp_attempts + 1
         WHERE id = $1
           AND email_otp_attempts < $2
           AND email_otp_hash = $3
         RETURNING id`,
        [user.id, MAX_OTP_ATTEMPTS, user.email_otp_hash]
      );

      if (attemptResult.rowCount === 0) {
        return res.status(429).json({
          error: 'Too many attempts or verification code changed. Request a new code.',
        });
      }

      return res.status(400).json({
        error: 'Invalid or expired verification code',
      });
    }

    await pool.query(
      `UPDATE users
       SET email_verified = TRUE,
           email_otp_hash = NULL,
           email_otp_expires_at = NULL,
           email_otp_attempts = 0
       WHERE id = $1`,
      [user.id]
    );

    return res.json({
      message: 'Email verified successfully. You can now log in.',
    });
  } catch (error) {
    console.error('Email verification failed:', error);
    return res.status(500).json({
      error: 'Email verification failed',
    });
  }
});

router.post('/resend-otp', async (req: Request, res: Response) => {
  const email = normalizeEmail(req.body.email);

  if (!validEmail(email)) {
    return res.status(400).json({ error: 'Enter a valid email address' });
  }

  try {
    const result = await pool.query(
      `SELECT id, email_verified, email_otp_last_sent_at,
              email_otp_resend_count
       FROM users
       WHERE email = $1`,
      [email]
    );

    if (
      result.rows.length === 0 ||
      result.rows[0].email_verified
    ) {
      return res.status(400).json({
        error: 'Unable to resend a verification code for this account',
      });
    }

    const user = result.rows[0];

    if (Number(user.email_otp_resend_count ?? 0) >= 2) {
      return res.status(429).json({
        error: "You have reached the maximum of 2 verification-code resends.",
      });
    }

    if (user.email_otp_last_sent_at) {
      const elapsed =
        (Date.now() -
          new Date(user.email_otp_last_sent_at).getTime()) /
        1000;

      if (elapsed < RESEND_COOLDOWN_SECONDS) {
        return res.status(429).json({
          error: 'Please wait before requesting another code',
        });
      }
    }

    const code = generateOtp();
    const otpHash = await createOtpHash(code);

    const updateResult = await pool.query(
      `UPDATE users
       SET email_otp_hash = $1,
           email_otp_expires_at = NOW() + INTERVAL '10 minutes',
           email_otp_attempts = 0,
           email_otp_resend_count = email_otp_resend_count + 1,
           email_otp_last_sent_at = NOW()
       WHERE id = $2
         AND email_verified = FALSE
         AND email_otp_resend_count < 2
         AND (email_otp_last_sent_at IS NULL OR
              email_otp_last_sent_at <= NOW() - ($3 * INTERVAL '1 second'))
       RETURNING id`,
      [otpHash, user.id, RESEND_COOLDOWN_SECONDS]
    );

    if (updateResult.rowCount === 0) {
      return res.status(429).json({
        error: "Resend limit reached or please wait before requesting another code.",
      });
    }

    try {
      await sendOtp(email, code);
    } catch (emailError) {
      console.error('OTP resend failed:', emailError);
      return res.status(503).json({
        error: 'Could not send the verification email. Please try later.',
      });
    }

    return res.json({
      message: 'A new verification code has been sent to the sandbox.',
    });
  } catch (error) {
    console.error('OTP resend failed:', error);
    return res.status(500).json({
      error: 'Could not resend the verification code',
    });
  }
});

router.post('/login', async (req: Request, res: Response) => {
  const email = normalizeEmail(req.body.email);
  const password =
    typeof req.body.password === 'string' ? req.body.password : '';

  if (!email || !password) {
    return res.status(400).json({
      error: 'Email and password are required',
    });
  }

  try {
    const result = await pool.query(
      `SELECT id, email, password_hash, email_verified,
              email_otp_hash
       FROM users
       WHERE email = $1`,
      [email]
    );

    if (result.rows.length === 0) {
      return res.status(401).json({
        error: 'Invalid email or password',
      });
    }

    const user = result.rows[0];
    const passwordMatches = await bcrypt.compare(
      password,
      user.password_hash
    );

    if (!passwordMatches) {
      return res.status(401).json({
        error: 'Invalid email or password',
      });
    }

    // Accounts created before OTP support have no pending OTP hash.
    // They remain usable rather than being unexpectedly locked out.
    if (!user.email_verified && user.email_otp_hash) {
      return res.status(403).json({
        error: 'Please verify your email before logging in',
        requiresVerification: true,
      });
    }

    const token = createToken({
      id: user.id,
      email: user.email,
    });

    return res.json({
      message: 'Login successful',
      user: { id: user.id, email: user.email },
      token,
    });
  } catch (error) {
    console.error('Login failed:', error);
    return res.status(500).json({ error: 'Login failed' });
  }
});

export default router;

router.post('/forgot-password', async (req: Request, res: Response) => {
  const email = normalizeEmail(req.body.email);

  if (!validEmail(email)) {
    return res.status(400).json({ error: 'Enter a valid email address' });
  }

  try {
    const result = await pool.query(
      'SELECT id FROM users WHERE email = $1 AND email_verified = TRUE',
      [email]
    );

    // Return the same message whether the account exists or not.
    const message =
      'If a verified account exists for that email, a reset link will be sent.';

    if (result.rows.length === 0) {
      return res.json({ message });
    }

    const token = randomBytes(32).toString('hex');
    const tokenHash = createHash('sha256').update(token).digest('hex');

    await pool.query(
      `UPDATE users
       SET password_reset_token_hash = $1,
           password_reset_expires_at = NOW() + INTERVAL '15 minutes'
       WHERE id = $2`,
      [tokenHash, result.rows[0].id]
    );

    const frontendUrl = process.env.FRONTEND_URL;

    if (!frontendUrl) {
      // Invalidate the token if email configuration is incomplete.
      await pool.query(
        `UPDATE users
         SET password_reset_token_hash = NULL,
             password_reset_expires_at = NULL
         WHERE id = $1`,
        [result.rows[0].id]
      );
      throw new Error('FRONTEND_URL is missing from server/.env');
    }

    const resetUrl =
      `${frontendUrl.replace(/\/+$/, '')}/?resetToken=${token}`;

    try {
      await sendPasswordResetLink(email, resetUrl);
    } catch (emailError) {
      await pool.query(
        `UPDATE users
         SET password_reset_token_hash = NULL,
             password_reset_expires_at = NULL
         WHERE id = $1`,
        [result.rows[0].id]
      );
      throw emailError;
    }

    return res.json({ message });
  } catch (error) {
    console.error('Forgot-password request failed:', error);
    return res.status(500).json({
      error: 'Could not process the request. Please try again later.',
    });
  }
});

router.post('/reset-password', async (req: Request, res: Response) => {
  const token =
    typeof req.body.token === 'string' ? req.body.token.trim() : '';
  const password =
    typeof req.body.password === 'string' ? req.body.password : '';

  if (!/^[a-f0-9]{64}$/i.test(token)) {
    return res.status(400).json({ error: 'Invalid or expired reset link' });
  }

  if (password.length < 8 || password.length > 72) {
    return res.status(400).json({
      error: 'Password must be between 8 and 72 characters',
    });
  }

  try {
    const tokenHash = createHash('sha256').update(token).digest('hex');
    const passwordHash = await bcrypt.hash(password, 12);

    const result = await pool.query(
      `UPDATE users
       SET password_hash = $1,
           password_reset_token_hash = NULL,
           password_reset_expires_at = NULL
       WHERE password_reset_token_hash = $2
         AND password_reset_expires_at > NOW()
         AND email_verified = TRUE
       RETURNING id`,
      [passwordHash, tokenHash]
    );

    if (result.rows.length === 0) {
      return res.status(400).json({
        error: 'Invalid or expired reset link. Please request a new one.',
      });
    }

    return res.json({
      message: 'Password updated successfully. You can now log in.',
    });
  } catch (error) {
    console.error('Password reset failed:', error);
    return res.status(500).json({ error: 'Could not reset password' });
  }
});
