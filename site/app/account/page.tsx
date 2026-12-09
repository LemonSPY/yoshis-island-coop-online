import Image from "next/image";
import Link from "next/link";
import { currentUser } from "@/lib/auth";
import AccountForm from "./AccountForm";

export const dynamic = "force-dynamic";

export default async function AccountPage() {
  const user = await currentUser();
  return <div className="site-shell"><div className="site-frame" style={{display:"block"}}><main className="account-page"><div className="account-card">
    <Image src="/splitsync-mark.svg" width={46} height={46} alt="SplitSync" />
    {user ? <><h1>Your account</h1><p>You’re signed in to SplitSync.</p><div className="account-info"><strong>{user.email}</strong>Cloud save and friend sharing are being connected to the client. Local game saves remain on your PC for now.</div><AccountForm signedIn /></> : <><h1>Join SplitSync.</h1><p>Create an account for the upcoming cloud save and friend features. The current client does not sync saves to this site yet.</p><AccountForm /></>}
    <Link className="account-back" href="/">← Back to SplitSync</Link>
  </div></main></div></div>;
}
