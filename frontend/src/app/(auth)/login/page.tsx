import { AccountForm } from "@/components/auth/AccountForm";
import { rolesFor } from "@/lib/auth/routes";

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ returnTo?: string | string[] }>;
}) {
  const { returnTo } = await searchParams;
  return (
    <AccountForm
      mode="login"
      {...(typeof returnTo === "string" && rolesFor(returnTo)
        ? { returnTo }
        : {})}
    />
  );
}
