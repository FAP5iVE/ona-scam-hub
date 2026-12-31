import { MerchantWorkspace } from "@/components/merchant/MerchantWorkspace";
import { pages } from "@/lib/copy";

export default function MerchantVerificationPage() {
  return (
    <section className="grid gap-4">
      <h1>{pages.merchantVerification.title}</h1>
      <p>{pages.merchantVerification.note}</p>
      <MerchantWorkspace view="verification" />
    </section>
  );
}
