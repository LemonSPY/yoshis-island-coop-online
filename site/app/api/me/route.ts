import { apiRoute, currentUser, json } from "@/lib/auth";

export async function GET() {
  return apiRoute(async () => {
  const user = await currentUser();
  return user ? json({ user }) : json({ error: "unauthorized" }, 401);
  });
}
