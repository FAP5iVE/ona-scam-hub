import { MerchantWorkspace } from "@/components/merchant/MerchantWorkspace";
import { pages } from "@/lib/copy";

export default function MerchantDashboardPage() {
  return (
    <section className="grid gap-4">
      <h1>{pages.merchantDashboard.title}</h1>
      <p>{pages.merchantDashboard.note}</p>
      <MerchantWorkspace view="dashboard" />
    </section>
  );
}
