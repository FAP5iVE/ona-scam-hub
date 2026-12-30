import { MyReports } from "@/components/account/MyReports";
import { pages } from "@/lib/copy";

export default function AccountPage() {
  return (
    <section className="grid gap-4">
      <h1>{pages.account.title}</h1>
      <p>{pages.account.note}</p>
      <MyReports />
    </section>
  );
}
