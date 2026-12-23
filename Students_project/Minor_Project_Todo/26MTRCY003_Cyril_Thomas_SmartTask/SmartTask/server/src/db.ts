import { Pool } from 'pg';
import dotenv from 'dotenv';

dotenv.config();

export const pool = new Pool({
  connectionString: process.env.DATABASE_URL || undefined,
  ssl: process.env.DATABASE_URL
    ? { rejectUnauthorized: false }
    : undefined,
  user: process.env.DB_USER || 'postgres',
  host: process.env.DB_HOST || 'localhost',
  database: process.env.DB_NAME || 'todoapp',
  password: process.env.DB_PASSWORD || 'password',
  port: parseInt(process.env.DB_PORT || '5432'),
});


export const initDatabase = async () => {
  const maxRetries = 10;
  const retryDelay = 3000;

  let client;

  for (let attempt = 1; attempt <= maxRetries; attempt++) {
    try {
      console.log(
        `Connecting to database (attempt ${attempt}/${maxRetries})...`
      );

      client = await pool.connect();
      break;
    } catch (error) {
      console.error(`Database connection attempt ${attempt} failed:`, error);

      if (attempt === maxRetries) {
        throw new Error(
          'Unable to connect to the database after 10 attempts.'
        );
      }

      await new Promise((resolve) => setTimeout(resolve, retryDelay));
    }
  }

  if (!client) {
    throw new Error('Database connection could not be established.');
  }

  try {
    await client.query(`
      CREATE TABLE IF NOT EXISTS users (
        id SERIAL PRIMARY KEY,
        email VARCHAR(255) NOT NULL UNIQUE,
        password_hash VARCHAR(255) NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
      )
    `);

    await client.query(`
      ALTER TABLE users
      ADD COLUMN IF NOT EXISTS email_verified BOOLEAN
      NOT NULL DEFAULT FALSE
    `);

    await client.query(`
      ALTER TABLE users
      ADD COLUMN IF NOT EXISTS email_otp_hash VARCHAR(255),
      ADD COLUMN IF NOT EXISTS email_otp_expires_at TIMESTAMP,
      ADD COLUMN IF NOT EXISTS email_otp_attempts INTEGER
      NOT NULL DEFAULT 0,
      ADD COLUMN IF NOT EXISTS email_otp_resend_count INTEGER
      NOT NULL DEFAULT 0,
      ADD COLUMN IF NOT EXISTS email_otp_last_sent_at TIMESTAMP,
      ADD COLUMN IF NOT EXISTS password_reset_token_hash VARCHAR(64),
      ADD COLUMN IF NOT EXISTS password_reset_expires_at TIMESTAMP
    `);

    await client.query(`
      CREATE TABLE IF NOT EXISTS todos (
        id SERIAL PRIMARY KEY,
        title VARCHAR(255) NOT NULL,
        completed BOOLEAN DEFAULT FALSE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        priority VARCHAR(10) NOT NULL DEFAULT 'Medium'
          CHECK (priority IN ('Low', 'Medium', 'High')),
        due_date DATE
      )
    `);

    await client.query(`
      ALTER TABLE todos
      ADD COLUMN IF NOT EXISTS priority VARCHAR(10)
      NOT NULL DEFAULT 'Medium'
      CHECK (priority IN ('Low', 'Medium', 'High'))
    `);

    await client.query(`
      ALTER TABLE todos
      ADD COLUMN IF NOT EXISTS due_date DATE
    `);

    await client.query(`
      ALTER TABLE todos
      ADD COLUMN IF NOT EXISTS user_id INTEGER
      REFERENCES users(id)
    `);

    console.log('Database initialized successfully');
  } catch (error) {
    console.error('Error initializing database:', error);
    throw error;
  } finally {
    client.release();
  }
};
