import { integer, sqliteTable, text, uniqueIndex } from "drizzle-orm/sqlite-core";

export const users = sqliteTable("users", {
  id: text("id").primaryKey(),
  email: text("email").notNull().unique(),
  passwordHash: text("password_hash").notNull(),
  salt: text("salt").notNull(),
  passwordIterations: integer("password_iterations").notNull().default(310000),
  createdAt: integer("created_at").notNull(),
});

export const sessions = sqliteTable("sessions", {
  tokenHash: text("token_hash").primaryKey(),
  userId: text("user_id").notNull().references(() => users.id),
  expiresAt: integer("expires_at").notNull(),
});

export const deviceTokens = sqliteTable("device_tokens", {
  tokenHash: text("token_hash").primaryKey(),
  userId: text("user_id").notNull().references(() => users.id),
  label: text("label").notNull(),
  expiresAt: integer("expires_at").notNull(),
  createdAt: integer("created_at").notNull(),
});

export const loginAttempts = sqliteTable("login_attempts", {
  key: text("key").primaryKey(),
  failures: integer("failures").notNull().default(0),
  lockedUntil: integer("locked_until").notNull().default(0),
});

export const saves = sqliteTable("saves", {
  id: text("id").primaryKey(),
  ownerId: text("owner_id").notNull().references(() => users.id),
  gameId: text("game_id").notNull(),
  label: text("label").notNull(),
  revision: integer("revision").notNull().default(0),
  updatedAt: integer("updated_at").notNull(),
});

export const saveRevisions = sqliteTable("save_revisions", {
  id: text("id").primaryKey(),
  saveId: text("save_id").notNull().references(() => saves.id),
  revision: integer("revision").notNull(),
  objectKey: text("object_key").notNull(),
  checksum: text("checksum").notNull(),
  size: integer("size").notNull(),
  clientVersion: text("client_version").notNull(),
  createdAt: integer("created_at").notNull(),
}, (table) => [uniqueIndex("save_revision_unique").on(table.saveId, table.revision)]);

export const saveMembers = sqliteTable("save_members", {
  saveId: text("save_id").notNull().references(() => saves.id),
  userId: text("user_id").notNull().references(() => users.id),
  role: text("role").notNull().default("editor"),
}, (table) => [uniqueIndex("save_member_unique").on(table.saveId, table.userId)]);

export const shareInvites = sqliteTable("share_invites", {
  codeHash: text("code_hash").primaryKey(),
  saveId: text("save_id").notNull().references(() => saves.id),
  creatorId: text("creator_id").notNull().references(() => users.id),
  expiresAt: integer("expires_at").notNull(),
  usedBy: text("used_by").references(() => users.id),
});
