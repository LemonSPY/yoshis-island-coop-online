import { clientUser, json } from "@/lib/auth";

export async function GET(request: Request) {
  const user = await clientUser(request);
  return user ? json({ user }) : json({ error: "unauthorized" }, 401);
}
