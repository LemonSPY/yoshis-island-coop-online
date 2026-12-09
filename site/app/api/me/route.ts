import { currentUser, json } from "@/lib/auth";

export async function GET() {
  const user = await currentUser();
  return user ? json({ user }) : json({ error: "Sign in required" }, 401);
}
