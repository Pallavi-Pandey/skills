import nodemailer from 'nodemailer';
import { Resend } from 'resend';

const getResendClient = () => {
  const apiKey = process.env.RESEND_API_KEY;

  if (!apiKey) {
    throw new Error('RESEND_API_KEY is missing from server/.env');
  }

  return new Resend(apiKey);
};

const getResendFrom = (): string => {
  const from = process.env.RESEND_FROM_EMAIL?.trim();

  if (!from) {
    throw new Error('RESEND_FROM_EMAIL is missing');
  }

  // Accept either a plain email or a formatted sender.
  if (from.includes('<') && from.includes('>')) {
    return from;
  }

  return `SmartTask <${from}>`;
};

const sendWithMailtrap = async (
  email: string,
  code: string
): Promise<void> => {
  const host = process.env.SMTP_HOST;
  const port = Number(process.env.SMTP_PORT || 2525);
  const user = process.env.SMTP_USER;
  const pass = process.env.SMTP_PASS;

  if (!host || !user || !pass) {
    throw new Error('Mailtrap SMTP configuration is missing');
  }

  const transporter = nodemailer.createTransport({
    host,
    port,
    secure: port === 465,
    auth: { user, pass },
  });

  await transporter.sendMail({
    from: '"SmartTask" <smarttask@example.com>',
    to: email,
    subject: 'Your SmartTask verification code',
    text: `Your SmartTask verification code is ${code}. It expires in 10 minutes.`,
    html: `
      <div style="font-family: Arial, sans-serif; max-width: 480px; margin: auto;">
        <h2>Verify your SmartTask email</h2>
        <p>Use this code to verify your email address:</p>
        <p style="font-size: 28px; font-weight: bold; letter-spacing: 6px;">
          ${code}
        </p>
        <p>This code expires in 10 minutes.</p>
        <p>If you did not request this code, you can ignore this email.</p>
      </div>
    `,
  });

  transporter.close();
};

export async function sendVerificationCode(
  email: string,
  code: string
): Promise<void> {
  const provider = (process.env.EMAIL_PROVIDER || 'mailtrap').toLowerCase();

  const subject = 'Your SmartTask verification code';
  const text = `Your SmartTask verification code is ${code}. It expires in 10 minutes.`;
  const html = `
    <div style="font-family: Arial, sans-serif; max-width: 480px; margin: auto;">
      <h2>Verify your SmartTask email</h2>
      <p>Use this code to verify your email address:</p>
      <p style="font-size: 28px; font-weight: bold; letter-spacing: 6px;">
        ${code}
      </p>
      <p>This code expires in 10 minutes.</p>
      <p>If you did not request this code, you can ignore this email.</p>
    </div>
  `;

  if (provider === 'mailtrap') {
    await sendWithMailtrap(email, code);
    return;
  }

  if (provider === 'resend') {
    const from = getResendFrom();

    const resend = getResendClient();
    const { data, error } = await resend.emails.send({
      from,
      to: [email],
      subject,
      text,
      html,
    });

    if (error) {
      console.error('Resend email delivery failed:', error.message);
      throw new Error('Could not send verification email through Resend');
    }

    if (!data?.id) {
      throw new Error('Resend did not confirm the email request');
    }

    return;
  }

  throw new Error('EMAIL_PROVIDER must be mailtrap or resend');
}

export async function sendPasswordResetLink(
  email: string,
  resetUrl: string
): Promise<void> {
  const provider = (process.env.EMAIL_PROVIDER || 'mailtrap').toLowerCase();

  const subject = 'Reset your SmartTask password';
  const text = `Use this link to reset your SmartTask password. The link expires in 15 minutes:\n\n${resetUrl}\n\nIf you did not request this, you can ignore this email.`;
  const html = `
    <div style="font-family: Arial, sans-serif; max-width: 480px; margin: auto;">
      <h2>Reset your SmartTask password</h2>
      <p>Click the button below to choose a new password.</p>
      <p>
        <a href="${resetUrl}"
           style="display:inline-block;padding:12px 20px;background:#4f46e5;color:#fff;text-decoration:none;border-radius:6px;">
          Reset password
        </a>
      </p>
      <p>This link expires in 15 minutes and can only be used once.</p>
      <p>If you did not request this, you can ignore this email.</p>
    </div>
  `;

  if (provider === 'mailtrap') {
    const host = process.env.SMTP_HOST;
    const port = Number(process.env.SMTP_PORT || 2525);
    const user = process.env.SMTP_USER;
    const pass = process.env.SMTP_PASS;

    if (!host || !user || !pass) {
      throw new Error('Mailtrap SMTP configuration is missing');
    }

    const transporter = nodemailer.createTransport({
      host,
      port,
      secure: port === 465,
      auth: { user, pass },
    });

    try {
      await transporter.sendMail({
        from: '"SmartTask" <smarttask@example.com>',
        to: email,
        subject,
        text,
        html,
      });
    } finally {
      transporter.close();
    }

    return;
  }

  if (provider === 'resend') {
    const from = getResendFrom();

    const resend = getResendClient();
    const { data, error } = await resend.emails.send({
      from,
      to: [email],
      subject,
      text,
      html,
    });

    if (error) {
      console.error('Password-reset email delivery failed:', error.message);
      throw new Error('Could not send password-reset email');
    }

    if (!data?.id) {
      throw new Error('Resend did not confirm the email request');
    }

    return;
  }

  throw new Error('EMAIL_PROVIDER must be mailtrap or resend');
}