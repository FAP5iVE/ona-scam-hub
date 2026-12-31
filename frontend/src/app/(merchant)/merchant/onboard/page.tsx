import { MerchantWorkspace } from "@/components/merchant/MerchantWorkspace";
import { pages } from "@/lib/copy";

export default function MerchantOnboardPage() {
  return (
    <section className="grid gap-4">
      <h1>{pages.merchantOnboard.title}</h1>
      <p>{pages.merchantOnboard.note}</p>
      <MerchantWorkspace view="onboard" />
    </section>
  );
}
