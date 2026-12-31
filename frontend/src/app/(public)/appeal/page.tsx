import { headers } from "next/headers";
import Link from "next/link";
import { AppealForm } from "@/components/appeal/AppealForm";
import { MyAppeals } from "@/components/appeal/MyAppeals";
import { appealCopy, pages } from "@/lib/copy";

export default async function AppealPage() {
  const role = (await headers()).get("x-ona-role");
  return (
    <section className="grid gap-4">
      <h1>{pages.appeal.title}</h1>
      <p>{pages.appeal.note}</p>
      {role === "reporter" || role === "merchant" ? (
        <>
          <AppealForm />
          <MyAppeals />
        </>
      ) : role ? (
        <p>{appealCopy.unavailableRole}</p>
      ) : (
        <Link href="/login?returnTo=%2Fappeal">{appealCopy.signIn}</Link>
      )}
    </section>
  );
}
