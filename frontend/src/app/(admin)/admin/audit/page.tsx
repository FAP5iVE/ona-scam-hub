import { AdminAudit } from "@/components/admin/AdminAudit";
import { pages } from "@/lib/copy";

export default function AuditPage() {
  return (
    <section className="grid min-w-0 gap-4">
      <h1>{pages.audit.title}</h1>
      <AdminAudit />
    </section>
  );
}
